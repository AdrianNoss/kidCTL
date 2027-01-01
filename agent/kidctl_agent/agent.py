"""Linux-Agent: Kern (``core.AgentCore``) plus Programmkontrolle, Mounts, Website-Filter, Spiele, Desktop."""

from __future__ import annotations

import asyncio
import logging
import os
import pwd
import re

from kidctl_common import protocol as p

from . import desktoptrust, gnomesearch, integrity, kidmounts, sdnotify
from .accounting import boottime
from .apps import scan_apps
from .apptime import AppIndex, AppTime, browser_process, free_process_ok
from .connection import Connection
from .core import STARTUP_SYNC, AgentCore  # noqa: F401 – STARTUP_SYNC: Weitergabe (Tests)
from .dnsfilter import DnsFilter

from .gamelimit import AppLimits, GameLimit
from .games import GameNames, bottles_program, game_id
from .gnomesearch import GnomeSearch
from .kidmounts import STEAM_ROOT, KidMounts, safe_home
from .lang import UserLanguages
from .loginlock import PERSON_UIDS, LoginLock, is_admin
from .procs import ProcEvents, pids_of, read_environ, read_proc
from .programs import LAUNCHERS, STEAM_KEY, STEAM_SYSTEM
from .rules import Decision
from .selfupdate import SelfUpdater
from .trayserver import TrayServer
from .usbmedia import UsbLinux
from .watcher import ProgramWatcher

log = logging.getLogger("kidctl.agent")

DESKTOP_EVERY = 2     # Takte (= 10 s): Desktop-Verknüpfungen erlaubter Programme vertrauen
APPS_EVERY = 6 * 3600.0  # installierte Anwendungen neu einlesen
TRAY_SETTLE = 60.0   # s nach dem Entsperren, bis die Meldung der Tray-App (alle 30 s) wieder zählt


# Bottles/Lutris als Flatpak (Desktop-Kategorie „Game“): gezählt werden die gestarteten Programme (games.py)
FLATPAK_LAUNCHERS = {"flatpak:com.usebottles.bottles", "flatpak:net.lutris.Lutris"}


def _is_launcher(key: str) -> bool:
    """Spiele-Launcher (Steam, Heroic, Lutris, Bottles) zählen nicht als Spiel – nur die gestarteten Spiele."""
    exe = key[4:] if key.startswith("exe:") else ""
    return key == STEAM_KEY or exe.startswith(STEAM_SYSTEM) or exe in LAUNCHERS or key in FLATPAK_LAUNCHERS


def own_program(key: str) -> bool:
    return key.startswith("exe:") and os.path.basename(key).startswith("kidctl")


def local_users() -> list[p.LocalUser]:
    return [p.LocalUser(username=u.pw_name, uid=u.pw_uid, full_name=u.pw_gecos.split(",")[0][:255])
            for u in pwd.getpwall()
            if u.pw_uid in PERSON_UIDS and re.fullmatch(p.USERNAME_PATTERN, u.pw_name)]


class Agent(AgentCore):
    admin_text = "Admin (wheel/sudo) oder Systemkonto"
    FEATURES = (p.FEATURE_SELF_UPDATE, p.FEATURE_FREE_APPS, p.FEATURE_APP_LIMITS, p.FEATURE_CHORES,
                p.FEATURE_TRUST, p.FEATURE_PAUSE, p.FEATURE_AI_CATEGORY)

    def __init__(self, logind, desktop, device: dict | None = None, tray_path: str | None = None) -> None:
        super().__init__(logind, desktop, device)
        self.apptime = AppTime.load()
        self.app_index = AppIndex(set())
        self.game_names = GameNames()
        self._game_of: dict[tuple[int, int], str | None] = {}  # Prozess -> Spiel-Schlüssel (Cache)
        self.playing: dict[str, dict[str, str]] = {}  # User -> {Spiel-Schlüssel: Name} („spielt gerade“)
        self.tray = TrayServer(self, tray_path)
        self._tray_seen: dict[str, bool] = {}        # User -> Tray-Symbol sichtbar (zuletzt entsperrt gemeldet)
        self._unlocked_since: dict[str, float] = {}  # User -> entsperrt seit (boottime)
        self.langs = UserLanguages()   # Sprache der Meldungen je Kind (Desktop-Sitzung)
        # GNOME-Suchanbieter nicht freigegebener Apps abschalten (nur mit echtem UserSession-Objekt)
        self.gnome_search = GnomeSearch(getattr(desktop, "_as_user", lambda *a: None))
        self.programs = ProgramWatcher(self)
        self.gamelimit = GameLimit(desktop, on_request=self.open_game_request_dialog, lang_of=self.lang_of)
        self.applimits = AppLimits(desktop, lang_of=self.lang_of)
        self.limit_running: dict[str, set[str]] = {}   # User -> Limits mit laufendem Programm (letzter Takt)
        self.game_keys: set[str] = set()   # Katalog-Apps der Kategorie „Game“ (ohne Launcher)
        self.gaming: set[str] = set()      # User mit laufendem Spiel (letzter gezählter Takt)
        self._day = None  # zuletzt gesehener lokaler Tag (Ablauf der Freigaben „nur heute“)
        self.mounts = KidMounts()
        self.usb = UsbLinux(pids_of=lambda uid: pids_of({uid}))
        self.dns = DnsFilter()
        self.procevents = ProcEvents(self.programs.on_exec, self.programs.on_fork)
        self.loginlock = LoginLock()
        self.self_updater = SelfUpdater()

    async def _self_update(self) -> tuple[str, str]:
        return await asyncio.to_thread(self.self_updater)

    # ---------- Plattform ----------

    def clock(self) -> float:
        return boottime()

    def is_admin_user(self, user: str) -> bool:
        return is_admin(user)

    def local_users(self) -> list[p.LocalUser]:
        return local_users()

    # ---------- Takt (Haken des Kerns) ----------

    async def _after_count(self, now, counting: set[str], delta: float) -> None:
        if delta:
            self._count_apps(counting, now.date(), delta)
        else:
            self.free_now = set()
            self.limit_running = {}
        self._collect_blocked_domains()
        await self._day_changed(now.date())

    async def _maintain(self) -> None:
        if self.mounts.releasable():  # aufgeschobenes Aushängen nach der Abmeldung nachholen
            await self.sync_mounts()
        await self.sync_usb()
        if self._ticks % DESKTOP_EVERY == 0:
            await asyncio.to_thread(self.trust_desktops)
            await asyncio.to_thread(self.sync_gnome_search)

    def pause_ready(self) -> bool:
        return bool(self.programs.base_exact)

    async def _pause_changed(self) -> None:
        await self.programs.apply_pause()

    async def _enforce_more(self, day, sessions, decisions: dict[str, Decision]) -> None:
        await self._enforce_games(day, sessions, decisions)
        await self.programs.scan()

    def _save_more(self, day) -> None:
        self.apptime.prune(day)
        self.apptime.save()

    def _ready(self) -> None:
        # Erst nach dem ersten Takt (Sperrliste geschrieben) bereit melden – die Unit
        # liegt vor systemd-user-sessions.service, Anmeldungen sind also erst danach möglich.
        sdnotify.notify("READY=1")

    async def _enforce_games(self, day, sessions, decisions: dict[str, Decision]) -> None:
        """Spiele-Limit je User mit Sitzung, solange Bildschirmzeit bleibt (sonst regelt der Enforcer)."""
        for s in sessions:
            if not (s.is_user_session and s.user in decisions and decisions[s.user].allowed):
                continue
            remaining = self.game_hard(s.user, day)
            procs = self._game_processes(s.uid, s.user) if remaining is not None and remaining <= 0 else []
            await self.gamelimit.step(s.user, s.uid, day, remaining, s.user in self.gaming, procs)
            await self.trust_limits(s.user, s.uid, day, s.user in self.gaming, self.limit_running.get(s.user, set()))
            if limits := self.app_limits(s.user):
                exhausted = any((h := self.limit_hard(s.user, day, lim)) is not None and h <= 0 for lim in limits)
                procs_by = self._limit_processes(s.uid, s.user) if exhausted else {}
                await self.enforce_limits(s.user, s.uid, day, self.limit_running.get(s.user, set()), procs_by)

    def _game_processes(self, uid: int, user: str) -> list[tuple[int, int]]:
        steam_lib = f"{STEAM_ROOT}/{user}/"
        out = []
        for pid in pids_of({uid}):
            info = read_proc(pid)
            if info is None:
                continue
            key = self._game_key(info, user) or self.app_index.key_for(info, steam_lib)
            if key and self.is_game(key, user):
                out.append((info.pid, info.start))
        return out

    def _limit_processes(self, uid: int, user: str) -> dict[str, list[tuple[int, int]]]:
        """Prozesse je Limit (Programm/Kategorie) des Users."""
        match = self.limit_matcher(user)
        out: dict[str, list[tuple[int, int]]] = {}
        if match is None:
            return out
        steam_lib = f"{STEAM_ROOT}/{user}/"
        for pid in pids_of({uid}):
            info = read_proc(pid)
            if info is None:
                continue
            key = self._game_key(info, user) or self.app_index.key_for(info, steam_lib)
            if key and own_program(key):
                continue
            for lk in match(key, info.exe, browser_process(info)):
                out.setdefault(lk, []).append((info.pid, info.start))
        return out

    async def _day_changed(self, today) -> None:
        """Freigaben „nur heute“ laufen um Mitternacht ab (auch offline): Programme neu prüfen
        (laufende werden beendet), Spielordner und Website-Filter angleichen."""
        last, self._day = self._day, today
        if last is None or last == today or self.policy is None:
            return
        if any(g.day in (last, today) for c in self.policy.children for g in c.temp_grants):
            log.info("Tageswechsel: Freigaben „nur heute“ neu angewendet")
            self.programs.policy_changed()
            await self.sync_mounts()
            await self.sync_dns()

    async def _report_more(self) -> None:
        await self.programs.flush(self.conn)
        await self.check_integrity()
        if boottime() - self._last_apps >= APPS_EVERY or self.programs.base_outdated():
            self._last_apps = boottime()  # nach pacman-Updates: Apps und Basisliste neu
            self.refresh_apps()
            await self.programs.refresh_base(self.app_exes(), self.policy_exes())
            self.refresh_index()  # Paket-Ordner
            if self.online:
                await self.conn.send(p.ReportApps(apps=self.apps))

    def refresh_apps(self) -> None:
        try:
            self.apps = scan_apps()
        except OSError:
            log.exception("Anwendungen nicht lesbar")
            return
        self.programs.names = {a.key: a.name for a in self.apps}
        self.programs.names_en = {a.key: a.name_en for a in self.apps if a.name_en}
        self.game_keys = {a.key for a in self.apps if "Game" in a.categories and not _is_launcher(a.key)}
        self.refresh_index()

    def refresh_index(self) -> None:
        # Shells nicht als Programmzeit zählen (Systemprozesse wie „sh -c …“ verfälschen sonst die Statistik)
        self.app_index = AppIndex({a.key for a in self.apps if "Shell" not in a.categories},
                                  self.programs.pkg_dirs)

    def trust_desktops(self) -> None:
        """Für Kinder im Modus „Sperren“ (noexec-Home): Desktop-Verknüpfungen erlaubter Programme
        root übergeben, damit KDE sie startet (siehe desktoptrust)."""
        for uid, (user, mode, allowed) in self.programs.targets().items():
            home = safe_home(user)
            if mode != "enforce" or home is None:
                continue
            try:
                desktoptrust.trust_desktop(home, uid, lambda t, a=allowed: desktoptrust.target_allowed(t, a))
            except Exception:
                log.exception("Desktop-Verknüpfungen von %s nicht prüfbar", user)

    def sync_gnome_search(self) -> None:
        """GNOME-Suchanbieter nicht freigegebener Apps für Kinder im Modus „Sperren“ abschalten (siehe
        gnomesearch); sonst früher abgeschaltete wieder einschalten. Nur bei laufender GNOME-Sitzung."""
        running = getattr(self.desktop, "running_desktop", None)
        if running is None:
            return
        targets = {user: (uid, mode, allowed) for uid, (user, mode, allowed) in self.programs.targets().items()}
        users = set(targets) | set(self.gnome_search.managed)
        if not users:
            return
        found = gnomesearch.providers()
        for user in sorted(users):
            try:
                uid = targets[user][0] if user in targets else pwd.getpwnam(user).pw_uid
            except KeyError:
                continue
            if running(uid) != "gnome":
                continue
            blocked = set()
            if user in targets and targets[user][1] == "enforce":
                allowed = targets[user][2]
                blocked = {d for d, target in found.items() if not desktoptrust.target_allowed(target, allowed)}
            try:
                self.gnome_search.sync(user, uid, blocked)
            except Exception:
                log.exception("GNOME-Suche von %s nicht anpassbar", user)

    async def sync_usb(self) -> None:
        """USB-Datenträger: Sperrliste für polkit, Einhängepunkte, Handys; Hinweise und Meldung an den Server."""
        try:
            found = await asyncio.to_thread(self.usb.scan)
            users = {s.user: s.uid for s in self._sessions if s.is_user_session}
            active = {s.user: s.uid for s in self._sessions if s.is_user_session and s.active}
            await self.usb_seen([f.media for f in found], users)
            await asyncio.to_thread(self.usb.apply, self.usb_blocked(), self.usb_allowed(), active, found)
        except Exception:
            log.exception("USB-Datenträger nicht angleichbar")

    async def sync_mounts(self) -> None:
        """noexec-Homes und Spiele-Bibliotheken an die Policy angleichen (systemd, im Thread)."""
        users = self.programs.users()
        kids = set(self.decisions(self.now_local()))  # alle zugeordneten Nicht-Admins
        try:
            await asyncio.to_thread(self.mounts.sync, users)
            await asyncio.to_thread(self.mounts.ensure_libraries, kids)
            await asyncio.to_thread(self.mounts.sync_libraries, self.locked_libraries())
        except Exception:
            log.exception("Mounts nicht angleichbar")

    def locked_libraries(self) -> set[str]:
        """Spieleordner von Kindern im Modus „Sperren“, deren Launcher nicht freigegeben ist
        (werden noexec eingehängt, siehe kidmounts)."""
        out = set()
        for user, mode, allowed in self.programs.targets().values():
            if mode != "enforce":
                continue
            for lib in kidmounts.libraries():
                enabled = (allowed.steam_enabled if lib.key == "steam"
                           else lib.exe in allowed.exes or os.path.realpath(lib.exe) in allowed.exes)
                if lib.installed.exists() and not enabled and safe_home(user) is not None:
                    out.add(str(lib.root / user))
        return out

    async def sync_dns(self) -> None:
        """Website-Filter an die Policy angleichen: Listen holen, Resolver + nftables (im Thread)."""
        if self.policy is None:
            return
        eligible = self.decisions(self.now_local())  # zugeordnete Nicht-Admins
        today = self.now_local().date()
        children = {c.id: (c.web_on(today), {u for u in self.users_of(c.id) if u in eligible})
                    for c in self.policy.children}
        refs = [r for web, _ in children.values() if web.mode == "blacklist" for r in web.lists]
        try:
            await asyncio.to_thread(self.dns.fetch_lists, refs, self.device)
            await asyncio.to_thread(self.dns.apply, children)
        except Exception:
            log.exception("Website-Filter nicht anwendbar")

    def web_children(self) -> dict[int, set[str]]:
        if self.policy is None:
            return {}
        eligible = self.decisions(self.now_local())
        out = {}
        for c in self.policy.children:
            users = {u for u in self.users_of(c.id) if u in eligible}
            if c.web.mode != "off" and users:
                out[c.id] = users
        return out

    def _run_checks(self) -> list[p.IntegrityCheck]:
        return ([integrity.check_pam(), integrity.check_nsswitch(), integrity.check_browser_policies()]
                + integrity.check_noexec(self.programs.users(), libraries=self.locked_libraries())
                + integrity.check_libraries(self.mounts.lib_problems)
                + integrity.check_dns(self.web_children(), self.dns.ports)
                + integrity.check_desktop_packages()
                + integrity.check_gdm_autologin(set(self.policy.users) if self.policy else set())
                + integrity.check_tray(self.tray_visible(boottime()), set(self.policy.users) if self.policy else set())
                + integrity.check_usb(bool(self.usb_blocked()), self.usb.problems))

    def tray_visible(self, now: float) -> dict[str, bool]:
        """Tray-Symbol je User sichtbar? GNOME schaltet auf dem Sperrbildschirm alle Erweiterungen ab (auch
        AppIndicator) – die Tray-App meldet dann „nicht sichtbar“. Es zählt daher nur, was sie bei entsperrter
        Sitzung meldet, frühestens ``TRAY_SETTLE`` s nach dem Entsperren; sonst gilt der letzte solche Wert."""
        unlocked = {s.user for s in self._sessions if s.is_user_session and not s.locked}
        self._unlocked_since = {u: self._unlocked_since.get(u, now) for u in unlocked}
        icons = self.tray.tray_icons()
        for user, visible in icons.items():
            if user in unlocked and now - self._unlocked_since[user] >= TRAY_SETTLE:
                self._tray_seen[user] = visible
        return {u: self._tray_seen[u] for u in icons if u in self._tray_seen}

    async def check_integrity(self) -> None:
        """Prüfen, Selbstverwaltetes (nftables, Resolver, Mounts) reparieren, bei Änderung melden."""
        try:
            checks = await asyncio.to_thread(self._run_checks)
            broken = [c for c in checks if not c.ok and c.id.split(":")[0] in ("dns", "home", "noexec")]
            if broken:
                log.warning("Integrität: %s – versuche Wiederherstellung",
                            "; ".join(f"{c.label}: {c.detail}" for c in broken))
                self.dns.reset()
                await self.sync_mounts()
                await self.sync_dns()
                checks = await asyncio.to_thread(self._run_checks)
        except Exception:
            log.exception("Integritätsprüfung fehlgeschlagen")
            return
        await self.report_integrity(checks)

    def policy_exes(self) -> set[str]:
        """Von den Eltern freigegebene Programme (auch eigene, nicht im Katalog)."""
        if self.policy is None:
            return set()
        today = self.now_local().date()
        return {k[4:] for c in self.policy.children for k in c.programs_on(today) if k.startswith("exe:")}

    def app_exes(self) -> set[str]:
        return {a.key[4:] for a in self.apps if a.key.startswith("exe:")}

    def _app_usage_report(self, today) -> p.AppUsageReport:
        apps = [p.AppUsageEntry(username=u, day=d, key=k, seconds=s, name=self.apptime.names.get(k, ""))
                for u, d, k, s in self.apptime.report_entries(today)]
        playing = [p.PlayingEntry(username=u, key=k, name=n)
                   for u, games in sorted(self.playing.items()) for k, n in sorted(games.items())]
        # immer senden (auch leer), damit „spielt gerade“ beim Server endet
        return p.AppUsageReport(entries=apps[:2000], playing=playing[:200])

    def _count_apps(self, users: set[str], day, delta: float) -> None:
        """Programmzeit: je User die Apps mit mindestens einem laufenden Prozess. Prozesse eines
        Steam-/Heroic-Spiels zählen für das Spiel (statt für Steam), außerdem „spielt gerade“."""
        alive: set[tuple[int, int]] = set()
        playing: dict[str, dict[str, str]] = {}
        gaming: set[str] = set()
        free_now: set[str] = set()
        limit_running: dict[str, set[str]] = {}
        for user in users:
            try:
                uid = pwd.getpwnam(user).pw_uid
            except KeyError:
                continue
            steam_lib = f"{STEAM_ROOT}/{user}"
            keys = set()
            free_keys = self.free_keys(user)
            free_seen = other_seen = False   # „zählt nicht“: nur Ausgenommenes, kein anderes Programm, kein Browser
            match = self.limit_matcher(user)
            hits: set[str] = set()   # Limits mit laufendem Programm (parallel laufende zählen einmal)
            for pid in pids_of({uid}):
                info = read_proc(pid)
                if info is None:
                    continue
                alive.add((info.pid, info.start))
                if match is not None:
                    pkey = self._game_key(info, user) or self.app_index.key_for(info, steam_lib + "/")
                    if not (pkey and own_program(pkey)):
                        hits |= match(pkey, info.exe, browser_process(info))
                if game := self._game_key(info, user):
                    keys.add(game)
                    other_seen = True
                    if game not in self.apptime.names:
                        home = safe_home(user) or ""
                        self.apptime.names[game] = self.game_names.name(game, home, steam_lib)
                    playing.setdefault(user, {})[game] = self.apptime.names[game]
                elif k := self.app_index.key_for(info, steam_lib + "/"):
                    keys.add(k)
                    if own_program(k):
                        pass   # KidCTL-Tray (GNOME: im Katalog) läuft immer – weder ausgenommen noch anderes Programm
                    elif free_keys and k in free_keys and free_process_ok(info):
                        free_seen = True
                    else:
                        other_seen = True
                elif free_keys and browser_process(info):
                    other_seen = True
            if free_seen and not other_seen:
                free_now.add(user)
            self.apptime.add(user, day, keys, delta)
            self.usage.add_limits(user, day, hits, delta)
            if hits:
                limit_running[user] = hits
            if any(self.is_game(k, user) for k in keys):
                self.usage.add_games(user, day, delta)
                gaming.add(user)
        self._game_of = {k: v for k, v in self._game_of.items() if k in alive}
        self.playing = playing
        self.gaming = gaming
        self.free_now = free_now
        self.limit_running = limit_running

    def _game_key(self, info, user: str) -> str | None:
        """Spiel eines Prozesses (Umgebung nur bei Kandidaten lesen: Spieleordner, Wine, Container)."""
        ident = (info.pid, info.start)
        if ident in self._game_of:
            return self._game_of[ident]
        roots = tuple(f"{lib.root}/{user}/" for lib in kidmounts.libraries())
        candidate = (info.exe.startswith(roots) or info.mnt_foreign
                     or os.path.basename(info.exe).startswith(("wine", "pv-", "proton")))
        env = read_environ(info.pid) if candidate else {}
        found = game_id(env)
        if found is None and (found := bottles_program(env, info.argv, info.uid)):
            self.apptime.names[found[0]] = found[1]   # Name aus der bottle.yml (beim Erkennen gelesen)
        key = found[0] if found else None
        self._game_of[ident] = key
        return key

    def _collect_blocked_domains(self) -> None:
        for cid, domain, source in self.dns.collect_blocked():
            users = sorted(self.users_of(cid))
            if users:
                self.programs.record_domain(users[0], domain, source)

    # ---------- Server-Ereignisse ----------

    async def _connected_more(self, conn: Connection) -> None:
        await self.programs.flush(conn)

    async def _policy_applied(self) -> None:
        self.programs.policy_changed()
        if self.programs.pkg_dirs_outdated(self.app_exes() | self.policy_exes()):
            await self.programs.refresh_base(self.app_exes(), self.policy_exes())  # neues eigenes Programm
            self.refresh_index()
        await self.sync_mounts()
        await self.sync_dns()

    # ---------- Lauf ----------

    async def _startup(self) -> None:
        self._last_apps = boottime()
        self.refresh_apps()
        await self.programs.refresh_base(self.app_exes(), self.policy_exes())
        self.refresh_index()  # Paket-Ordner
        await self.sync_mounts()  # vor der Bereit-Meldung -> vor allen Logins
        await self.sync_dns()
        self.procevents.start()

    async def _shutdown(self) -> None:
        self.procevents.stop()
        self.apptime.save()
