"""Programm-Whitelist durchsetzen: Prozesse zugeordneter Kinder prüfen, ggf. beenden, protokollieren."""

from __future__ import annotations

import asyncio
import itertools
import logging
import os
import pwd
import signal
import subprocess
from datetime import datetime, timezone

from kidctl_common import protocol as p
from kidctl_common import tray as t

from . import store
from .accounting import boottime
from kidctl_common import i18n
from kidctl_common.i18n import _

from .dnsfilter import site_of, source_code
from .procs import pids_of, read_environ, read_proc
from .kidmounts import STEAM_ROOT
from . import pkgdb
from .programs import (EXEC_DIRS, MAX_ANCESTORS, Allowed, Verdict, base_paths, classify, closure, group_members, load_base,
                       package_dirs, service_exes)

log = logging.getLogger("kidctl.programs")

BLOCKED_FILE = "blocked.json"
MAX_PENDING = 500
REPORT_DEDUP = {"audit": 600.0, "enforce": 60.0, "domain": 600.0}  # gleiche Meldung höchstens so oft
NOTIFY_DEDUP = 60.0
PAUSE = "pause"   # Modus in ``effective``: Familienpause, nur die dort erlaubten Programme laufen
MAX_FORKS = 65536  # gemerkte Eltern aus fork()-Events (älteste fallen heraus)
RECENT_SECONDS = 24 * 3600  # gesperrte Einträge für „Freigabe anfragen“ so lange anbieten
RECENT_MAX = 100            # je User
NOT_REQUESTABLE = {"DNS-over-HTTPS-Anbieter"}  # Domain-Sperren, die eine Freigabe nicht aufhebt
# Leere Argumentliste: meist mitten im exec() gelesen -> kurz warten und erneut lesen
EMPTY_ARGV_RETRIES = 5
# Dienste, die der systemd-Benutzerdienst so kurz nach einer Anmeldung startet, kommen vom System (z. B. GNOME
# Software als Hintergrunddienst) – gesperrt und protokolliert, aber ohne Benachrichtigung
LOGIN_QUIET_SECONDS = 90
CLK_TCK = os.sysconf("SC_CLK_TCK")
DBUS_DAEMONS = {"dbus-daemon", "dbus-broker", "dbus-broker-launch"}
EMPTY_ARGV_DELAY = 0.05  # Sekunden


class ProgramWatcher:
    def __init__(self, agent, kill=os.kill, read=read_proc, list_pids=pids_of, clock=boottime) -> None:
        self.agent = agent
        self.kill, self.read, self.list_pids, self.clock = kill, read, list_pids, clock
        self.spec = load_base()
        self.base_exact: frozenset[str] = frozenset()  # aus der Paketkette (refresh_base)
        self.pkg_dirs: dict[str, tuple[str, ...]] = {}  # App -> eigene Paket-Ordner (refresh_base)
        # Elternkette von Prozessen, die nur über ihre Abstammung erlaubt sind (Steam, Launcher,
        # Electron): Verwaiste Prozesse (z. B. wineserver) behalten sie bei erneuter Prüfung
        self.lineage: dict[tuple[int, int], tuple] = {}
        self._seen: set[tuple[int, int]] = set()  # Abstammungen, die schon einen Scan überstanden haben
        # Kind-PID -> Eltern-PID beim fork() (Netlink): Die echte Abstammung bleibt erhalten, auch wenn der
        # Elternprozess endet und das Kind an einen Subreaper (systemd --user) umgehängt wird
        self.forks: dict[int, int] = {}
        self.db = pkgdb.detect()   # Paketverwaltung (pacman bzw. dpkg)
        self._db_mtime: float | None = None
        self._pkg_input: frozenset[str] = frozenset()  # Programme, für die pkg_dirs berechnet sind
        self.names: dict[str, str] = {}             # App-Schlüssel -> Anzeigename (aus .desktop, deutsch bevorzugt)
        self.names_en: dict[str, str] = {}          # App-Schlüssel -> englischer Name (Name= ohne Sprachzusatz)
        self.handled: set[tuple] = set()  # bereits geprüfte Prozesse (ProcInfo.ident)
        self.last_report: dict[tuple[str, str], float] = {}
        self.last_notify: dict[tuple[str, str], float] = {}
        # Kürzlich Gesperrtes je User (für „Freigabe anfragen“): Schlüssel -> (Eintrag, Zeitpunkt monoton)
        self.recent: dict[str, dict[str, tuple[t.BlockedItem, float]]] = {}
        self.pending: list[p.BlockedEvent] = [
            p.BlockedEvent.model_validate(e) for e in (store.load(BLOCKED_FILE) or {}).get("events", [])]
        self._targets: dict[int, tuple[str, str, Allowed]] | None = None
        self._effective = None   # wie ``_targets``, mit Familienpause
        self._pause_quiet = False   # Beginn der Pause: Laufendes ohne einzelne Hinweise schließen (Vorwarnung kam schon)
        self._tasks: set[asyncio.Task] = set()

    # ---------- Zielmenge aus der Policy ----------

    def policy_changed(self) -> None:
        self._targets = self._effective = None
        self.handled.clear()  # Freigaben können sich geändert haben

    async def apply_pause(self) -> None:
        """Familienpause hat begonnen oder geendet: sofort anwenden."""
        self.policy_changed()
        self._pause_quiet = True
        try:
            await self.scan()
        finally:
            self._pause_quiet = False

    def targets(self) -> dict[int, tuple[str, str, Allowed]]:
        """UID -> (User, Modus, Erlaubt) für zugeordnete Nicht-Admins mit Programmkontrolle (laut Policy, ohne
        Familienpause – danach richten sich auch die Mounts)."""
        if self._targets is None:
            self._targets = self._build()
        return self._targets

    def effective(self) -> dict[int, tuple[str, str, Allowed]]:
        """Wie ``targets``, aber für User in der Familienpause Modus ``PAUSE`` mit den dort erlaubten Programmen."""
        if self._effective is None:
            self._effective = {**self.targets(), **self._build(self.agent.pause_users)}
        return self._effective

    def _build(self, paused: set[str] | None = None) -> dict[int, tuple[str, str, Allowed]]:
        out = {}
        pol = self.agent.policy
        if pol is None or (paused is not None and not paused):
            return out
        children = {c.id: c for c in pol.children}
        now = self.agent.now_local()
        today = now.date()
        eligible = self.agent.decisions(now)  # ohne Admins
        for user, child_id in pol.users.items():
            child = children.get(child_id)
            if child is None or user not in eligible or (child.program_mode == "off" if paused is None else user not in paused):
                continue
            try:
                pw = pwd.getpwnam(user)
            except KeyError:
                continue
            uid, home = pw.pw_uid, pw.pw_dir
            keys = set(child.programs_on(today)) if paused is None else self.agent.pause_keys(user, today)
            out[uid] = (user, child.program_mode if paused is None else PAUSE,
                        Allowed(self.spec.globs, keys, self.base_exact, self.spec.excludes,
                                steam_root=f"{STEAM_ROOT}/{user}/", pkg_dirs=self.pkg_dirs, home=home))
        return out

    # ---------- Prüfen ----------

    async def scan(self) -> None:
        targets = self.effective()
        if not targets:
            return
        alive = set()
        for pid in self.list_pids(set(targets)):
            ident = await self.check_pid(pid)
            if ident:
                alive.add(ident)
        self.handled &= alive  # beendete Prozesse vergessen
        live = {i[:2] for i in alive}
        # Beendete erst eine Runde später vergessen: Ihre Kinder warten evtl. noch auf die Prüfung
        self.lineage = {k: v for k, v in self.lineage.items() if k in live or k not in self._seen}
        self._seen = set(self.lineage)

    def on_exec(self, pid: int) -> None:
        """Netlink-Callback (synchron) – Prüfung als Task."""
        task = asyncio.get_running_loop().create_task(self.check_pid(pid))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def on_fork(self, parent: int, child: int) -> None:
        """Netlink-Callback: Elternprozess merken (PID-Wiederverwendung überschreibt den Eintrag)."""
        forks = self.forks
        forks.pop(child, None)
        forks[child] = parent
        if len(forks) > MAX_FORKS:
            del forks[next(iter(forks))]

    async def check_pid(self, pid: int) -> tuple | None:
        targets = self.effective()
        if not targets:
            return None
        info = self.read(pid)
        for _retry in range(EMPTY_ARGV_RETRIES):
            if info is None or info.uid not in targets or info.argv:
                break
            await asyncio.sleep(EMPTY_ARGV_DELAY)
            info = self.read(pid)
        if info is None or info.uid not in targets:
            return None
        if info.ident in self.handled:
            return info.ident
        self.handled.add(info.ident)
        user, mode, allowed = targets[info.uid]
        if mode in ("enforce", PAUSE) and not self.base_exact:
            mode = "audit"  # Sicherung: ohne Basisliste nie beenden (würde die Sitzung zerstören)
        chain: tuple | None = None

        def ancestors():
            nonlocal chain  # einmal lesen (auch fürs Merken und die Diagnose)
            if chain is None:
                chain = tuple(itertools.islice(self._ancestors(info), MAX_ANCESTORS))
            return chain
        verdict = classify(info, allowed, ancestors=ancestors, environ=lambda: read_environ(info.pid))
        if verdict is None:
            if chain is not None:
                # Kette merken: Kurzlebige Kinder (z. B. pv-try-setlocale) finden sie auch dann noch,
                # wenn dieser Prozess bei ihrer Prüfung schon beendet ist
                self.lineage.setdefault((info.pid, info.start), chain)
            return info.ident
        name = self.names.get(verdict.key, verdict.name)
        if mode == PAUSE:   # nicht ins Sperrprotokoll, keine Freigabe-Anfrage: das Programm ist nur gerade zu
            try:
                self.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if not self._pause_quiet and not login_service(info, ancestors(), self._session_starts(info.uid)):
                await self._notify_pause(user, info.uid, verdict.key, name)
            log.info("In der Familienpause geschlossen: %s (%s) von %s, PID %s", name, verdict.key, user, pid)
            return info.ident
        if mode == "enforce":
            try:
                self.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if login_service(info, ancestors(), self._session_starts(info.uid)):
                log.info("Dienst beim Login gesperrt (ohne Benachrichtigung): %s von %s", name, user)
            else:
                if verdict.grantable:
                    self.remember(user, "program", verdict.key, name)
                await self._notify(user, info.uid, verdict.key, name, verdict.grantable)
        new = self._record(user, verdict, name, audit=mode != "enforce")
        # Log gedrosselt wie das Protokoll (z. B. Firefox startet viele Prozesse)
        log.log(logging.WARNING if new else logging.DEBUG, "%s: %s (%s%s) von %s, PID %s; Eltern: %s; Aufruf: %s",
                "Gesperrt" if mode == "enforce" else "Protokolliert (würde sperren)", name, verdict.key,
                f", {verdict.detail}" if verdict.detail else "", user, pid, _describe(info, ancestors()),
                " ".join(info.argv)[:300])
        return info.ident

    def _session_starts(self, uid: int) -> list[int] | None:
        # nur echte Anmeldungen – der systemd-Benutzerdienst ist selbst eine Sitzung (Klasse manager)
        leaders = [s.leader for s in getattr(self.agent, "_sessions", [])
                   if s.uid == uid and s.leader and s.is_user_session]
        # Leiter beendet = Sitzung im Abbau (Liste wird nur alle paar Sekunden gelesen) – wie unbekannt
        return [info.start for pid in leaders if (info := read_proc(pid)) is not None] or None

    async def _notify(self, user: str, uid: int, key: str, name: str, grantable: bool = True) -> None:
        now = self.clock()
        if now - self.last_notify.get((user, key), -1e9) < NOTIFY_DEDUP:
            return
        self.last_notify[(user, key)] = now
        with i18n.use(self.agent.lang_of(user)):
            name = self.display_name(key, name)
            title = _("Programm gesperrt")
            if not grantable:
                body, action = _("„{name}“ ist nicht freigegeben.").format(name=name), None
            else:
                body = _("„{name}“ ist nicht freigegeben. Du kannst deine Eltern um Freigabe bitten.").format(name=name)
                action = _("Freigabe anfragen")
        if action is None:
            await self.agent.desktop.notify(user, uid, title, body)
            return

        async def ask(u: str) -> None:
            await self.agent.open_access_dialog(u, key)
        await self.agent.desktop.notify(user, uid, title, body, on_action=ask, action=action)

    async def _notify_pause(self, user: str, uid: int, key: str, name: str) -> None:
        now = self.clock()
        if now - self.last_notify.get((user, key), -1e9) < NOTIFY_DEDUP:
            return
        self.last_notify[(user, key)] = now
        with i18n.use(self.agent.lang_of(user)):
            title = _("Familienpause")
            body = _("„{name}“ ist in der Familienpause nicht erlaubt.").format(name=self.display_name(key, name))
        await self.agent.desktop.notify(user, uid, title, body)

    def display_name(self, key: str, fallback: str) -> str:
        """Programmname in der aktuellen Sprache (englischer Name aus der .desktop-Datei, falls vorhanden)."""
        if i18n.current() != "de" and (en := self.names_en.get(key)):
            return en
        return self.names.get(key, fallback)

    def remember(self, user: str, kind: str, key: str, name: str) -> None:
        """Gesperrten Eintrag für „Freigabe anfragen“ merken (Websites je Hauptdomain)."""
        items = self.recent.setdefault(user, {})
        old = items.pop(key, None)
        item = t.BlockedItem(access_kind=kind, key=key, name=name, last_at=datetime.now(timezone.utc),
                             count=old[0].count + 1 if old else 1)
        items[key] = (item, self.clock())
        while len(items) > RECENT_MAX:
            del items[next(iter(items))]

    def recent_items(self, user: str) -> list[t.BlockedItem]:
        """Kürzlich Gesperrtes, neuestes zuerst (ältere als ``RECENT_SECONDS`` entfallen)."""
        now = self.clock()
        items = self.recent.get(user, {})
        for key in [k for k, (_i, at) in items.items() if now - at > RECENT_SECONDS]:
            del items[key]
        return [i for i, _at in sorted(items.values(), key=lambda x: -x[1])]

    def _record(self, user: str, verdict, name: str, audit: bool, kind: str = "program") -> bool:
        """Ins Protokoll aufnehmen (gedrosselt je User + Schlüssel). True = neu aufgenommen."""
        now = self.clock()
        k = (user, verdict.key)
        dedup = REPORT_DEDUP["domain" if kind == "domain" else "audit" if audit else "enforce"]
        if now - self.last_report.get(k, -1e9) < dedup:
            return False
        self.last_report[k] = now
        self.pending.append(p.BlockedEvent(username=user, at=datetime.now(timezone.utc), kind=kind,
                                           key=verdict.key[:512], name=name[:255], detail=verdict.detail[:255],
                                           audit=audit, detail_code=verdict.code[:32], detail_arg=verdict.arg[:255]))
        del self.pending[:-MAX_PENDING]
        self._save()
        return True

    def _save(self) -> None:
        store.save(BLOCKED_FILE, {"events": [e.model_dump(mode="json") for e in self.pending]})

    def _ancestors(self, info):
        """Elternkette; bei gemerkter Abstammung (des Prozesses oder eines Vorfahren) die damalige.
        Eltern laut fork()-Event haben Vorrang vor ``ppid`` (nach Umhängen an einen Subreaper)."""
        if (saved := self.lineage.get((info.pid, info.start))) is not None:
            yield from saved
            return
        child_start = info.start
        pid = self.forks.get(info.pid, info.ppid)
        for _step in range(2 * MAX_ANCESTORS):
            if pid <= 1:
                return
            parent = self.read(pid)
            if parent is None or parent.start > child_start:
                # schon beendet: gemerkte Kette dieses Elternprozesses (PID-Wiederverwendung ist in
                # dem kurzen Fenster ausgeschlossen – das Kind hing eben noch an ihm), sonst über
                # dessen fork()-Eltern weiter (z. B. beendete Subshell eines Skripts)
                saved = next((c for (p, _), c in self.lineage.items() if p == pid), None)
                if saved is not None:
                    yield from saved
                    return
                if pid not in self.forks:
                    return
                pid = self.forks[pid]
                continue
            yield parent
            if (saved := self.lineage.get((parent.pid, parent.start))) is not None:
                yield from saved
                return
            child_start = parent.start
            pid = self.forks.get(parent.pid, parent.ppid)

    def users(self) -> set[str]:
        """Kinder im Modus „Sperren“ (für noexec-Home) – „Nur protokollieren“ sperrt nichts."""
        return {user for user, mode, _allowed in self.targets().values() if mode == "enforce"}

    def record_domain(self, user: str, domain: str, detail: str) -> bool:
        if detail not in NOT_REQUESTABLE:
            site = site_of(domain)
            self.remember(user, "domain", f"domain:{site}", site)
        code, arg = source_code(detail)
        return self._record(user, Verdict(f"domain:{domain}", domain, detail, code=code, arg=arg), domain,
                            audit=False, kind="domain")

    # ---------- Basisliste aus der Paketkette ----------

    def base_outdated(self) -> bool:
        try:
            return self.db is not None and os.stat(self.db.db_path).st_mtime != self._db_mtime
        except OSError:
            return False

    def pkg_dirs_outdated(self, exes: set[str]) -> bool:
        """Freigegebene Programme, deren Paket-Ordner noch nicht berechnet sind (z. B. neues eigenes
        Programm der Eltern wie /usr/bin/git -> /usr/lib/git-core)."""
        return not exes <= self._pkg_input

    async def refresh_base(self, app_exes: set[str], extra: set[str] = frozenset()) -> None:
        """Basisliste neu berechnen (Paketdatenbank, im Thread). Bei Fehlern bleibt die alte erhalten.
        ``extra``: weitere freigegebene Programme (eigene Programme der Eltern) – nur für Paket-Ordner,
        nicht aus der Basisliste genommen."""
        if self.db is None:
            log.error("Keine bekannte Paketverwaltung (pacman/dpkg) – Basisliste leer")
            return
        try:
            mtime = os.stat(self.db.db_path).st_mtime
            exact = await asyncio.to_thread(_compute_base, self.spec.packages, app_exes, self.spec.excludes,
                                            self.spec.groups, self.db)
            pkg_dirs = await asyncio.to_thread(_compute_pkg_dirs, app_exes | extra, self.db)
            self._pkg_input = frozenset(app_exes | extra)
        except (OSError, subprocess.SubprocessError) as e:
            log.error("Basisliste nicht berechenbar (%s) – Programmkontrolle protokolliert nur", e)
            return
        self.base_exact, self.pkg_dirs, self._db_mtime = exact, pkg_dirs, mtime
        self.policy_changed()
        log.info("Basisliste: %d Programme aus %d Wurzelpaketen und Gruppen %s", len(exact),
                 len(self.spec.packages), ", ".join(self.spec.groups) or "–")

    # ---------- Server ----------

    async def flush(self, conn) -> None:
        if not self.pending or conn is None or not conn.connected:
            return
        batch = list(self.pending)
        if await conn.send(p.BlockedReport(events=batch)):
            self.pending = self.pending[len(batch):]
            self._save()


def _describe(info, chain: tuple) -> str:
    """Elternkette fürs Log (Diagnose, z. B. abgerissene Kette bei Launchern)."""
    parts = [f"{a.pid}:{os.path.basename(a.exe)}" for a in chain[:10]]
    last = chain[-1].ppid if chain else info.ppid
    if last > 1:
        parts.append(f"{last}:<nicht lesbar>")
    return " ← ".join(parts) or "–"


def login_service(info, ancestors, session_starts: list[int] | None) -> bool:
    """Vom systemd-Benutzerdienst des Users kurz nach einer Anmeldung gestartet (Dienst der Anmeldung).
    ``session_starts``: Startzeiten (Ticks) der Sitzungsleiter des Users; ``None`` = noch keine Sitzung bekannt
    (die Sitzungsliste wird nur alle paar Sekunden gelesen – dann gerade erst angemeldet)."""
    # D-Bus-Aktivierung über dbus-daemon (Ubuntu/Debian): dessen Prozesse zwischen Dienst und systemd überspringen
    parent = next((a for a in ancestors if os.path.basename(a.exe) not in DBUS_DAEMONS), None)
    if parent is None or parent.uid != info.uid or os.path.basename(parent.exe) != "systemd":
        return False
    if session_starts is None:
        return True
    return any(0 <= info.start - start < LOGIN_QUIET_SECONDS * CLK_TCK for start in session_starts)


def _compute_base(packages: list[str], app_exes: set[str], excludes: list[str],
                  groups: list[str] = (), db=None) -> frozenset[str]:
    db = db or pkgdb.detect()
    deps, provides, pkg_groups = db.packages()
    roots = list(packages) + group_members(pkg_groups, list(groups))
    pkgs = sorted(closure(deps, provides, roots))
    if not pkgs:
        return frozenset()
    files = [f for f in db.files(pkgs) if os.path.isfile(f) and os.access(f, os.X_OK)]
    services = service_exes()
    log.info("Basisliste: %d Programme aus Sitzungsdiensten (Autostart, D-Bus, systemd --user)", len(services))
    # Dienst-Programme liegen teils unter /usr/share (gjs-Skripte von GNOME Shell und GNOME-Apps)
    # Ausführbare Dateien der Pakete auch unter /usr/share (z. B. apport, Ubuntus Migrationsskripte)
    return (base_paths(files, app_exes, excludes, dirs=EXEC_DIRS + ("/usr/share/",))
            | base_paths(sorted(services), app_exes, excludes, dirs=("/usr/",)))


def _compute_pkg_dirs(app_exes: set[str], db=None) -> dict[str, tuple[str, ...]]:
    return package_dirs((db or pkgdb.detect()).listing(), app_exes)
