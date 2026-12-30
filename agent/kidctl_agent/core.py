"""Plattformneutraler Kern des Agenten: Policy-Cache, Entscheidungen, Zählung, Durchsetzung der
Bildschirmzeit, Chat/Tray-Schnittstelle und Server-Synchronisation.

Linux (``agent.Agent``) und Windows (``win.agent.WinAgent``) ergänzen ihn über die Haken ``_after_count``,
``_maintain``, ``_enforce_more``, ``_save_more``, ``_startup``, ``_report_more``, ``_ready`` und
``_policy_applied`` sowie die Plattformobjekte (Sitzungen, Desktop, Login-Sperre, Tray-Server, Sprachen).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from kidctl_common import applimits as al
from kidctl_common import i18n
from kidctl_common import protocol as p
from kidctl_common import tray as t
from kidctl_common.freeapps import never_free
from kidctl_common.i18n import _, ngettext

from . import store
from .accounting import Usage
from .chat import NEW, ChatStore, Outbox, new_client_msg_id
from .connection import Connection
from .enforcer import Enforcer
from . import trust
from .pause import FamilyPause
from .rules import Decision, blocks_on, day_limits, evaluate, game_limit, hard_seconds, is_locked

BACKLOG_SETTLE = 2.0   # s Ruhe nach der letzten nachgeholten Nachricht, bevor die Sammelmeldung kommt

log = logging.getLogger("kidctl.agent")

TICK = 5.0            # Sekunden
SAVE_EVERY = 6        # Takte (= 30 s)
REPORT_EVERY = 60.0   # Sekunden
# Nach dem Start kurz auf die aktuelle Policy vom Server warten, bevor durchgesetzt wird –
# sonst kann die (ältere) gecachte Policy einen Fehlalarm auslösen. Gezählt wird trotzdem.
STARTUP_SYNC = 10.0   # Sekunden
DEFAULT_TZ = "Europe/Berlin"
OUTBOX_MAX_PER_USER = 20  # ungesendete Nachrichten/Anfragen je Benutzer (Tray-App)
UPDATE_DEBOUNCE = 60.0    # s zwischen zwei Updates auf Knopfdruck (Doppelklick, wiederholtes Senden)


def _chat_texts(msg: p.ChatMessage, change: str) -> tuple[str, str]:
    """(Titel, Text) der Benachrichtigung zu einer neuen Nachricht bzw. Entscheidung (aktuelle Sprache)."""
    if change == NEW and not msg.from_child:
        return _("Nachricht von {name}").format(name=msg.sender_name), msg.body
    if msg.kind == "extension_request":
        if msg.status != "approved":
            return _("Verlängerung abgelehnt"), _("{name} hat die Anfrage abgelehnt.").format(name=msg.sender_name)
        parts = []
        if msg.approved_minutes:
            parts.append(_("+{n} Minuten").format(n=msg.approved_minutes))
        if msg.approved_window_end:
            parts.append(_("bis {time} Uhr").format(time=f"{msg.approved_window_end:%H:%M}"))
        title = _("Spielzeit verlängert") if msg.request_target == "games" else _("Verlängerung genehmigt")
        return title, _(" und ").join(parts) or _("Genehmigt.")
    if msg.kind == "chore_done":
        if msg.status == "expired":
            return _("Aufgabe nicht bestätigt"), _("„{name}“ wurde nicht rechtzeitig bestätigt.").format(
                name=msg.chore_name)
        if msg.status != "approved":
            return _("Aufgabe nicht anerkannt"), _("Deine Eltern haben „{chore}“ nicht bestätigt.").format(
                chore=msg.chore_name)
        tomorrow = msg.credit_day is not None and msg.credit_day > datetime.now().date()   # Systemuhr: nur Text
        text = (_("+{n} Minuten für morgen") if tomorrow else _("+{n} Minuten")).format(n=msg.approved_minutes or 0)
        return _("Aufgabe bestätigt"), f"„{msg.chore_name}“: {text}"
    if msg.status != "approved":
        return _("Freigabe abgelehnt"), _("„{name}“ bleibt gesperrt.").format(name=msg.access_name)
    text = _("„{name}“ ist heute erlaubt.") if msg.access_scope == "today" else _("„{name}“ ist ab jetzt erlaubt.")
    return _("Freigabe erteilt"), text.format(name=msg.access_name)


class AgentCore:
    """Gemeinsamer Ablauf. Unterklassen setzen ``self.tray``, ``self.loginlock`` und ``self.langs``
    und liefern ``clock()``, ``is_admin_user(user)`` und ``local_users()``."""

    admin_text = "Admin"   # für die Log-Warnung bei zugeordneten Admins

    def __init__(self, logind, desktop, device: dict | None = None) -> None:
        self.logind = logind
        self.desktop = desktop
        self.enforcer = Enforcer(logind, desktop, on_request=self.open_request_dialog, lang_of=self.lang_of)
        self.pause = FamilyPause(desktop, lang_of=self.lang_of)
        self.usage = Usage.load()
        self.chat = ChatStore.load()
        self.outbox = Outbox.load()
        self.device = device
        self._integrity: list[p.IntegrityCheck] | None = None  # zuletzt gemeldet
        self.apps: list[p.AppEntry] = []
        self._sessions: list = []
        self.policy: p.Policy | None = store.load(store.POLICY_FILE, p.Policy.model_validate)
        try:
            self.conn = Connection(device, self) if device else None
        except ValueError as e:  # z. B. http:// ohne --insecure-http: offline weiter durchsetzen
            log.error("Keine Serververbindung: %s", e)
            self.conn = None
        self._ticks = 0
        self._admin_warned: set[str] = set()
        self._started = self.clock()
        self.game_keys: set[str] = set()   # Katalog-Apps der Kategorie „Game“ (ohne Launcher)
        # User, bei denen im letzten Takt nur „zählt nicht“-Programme liefen (setzt die Plattform in ``_after_count``)
        self.free_now: set[str] = set()
        self._synced = self.conn is None  # ohne Server: sofort gecachte Policy durchsetzen
        # Chat-Abgleich je Kind: (Zeitpunkt der Anfrage, erster Abgleich?) – Nachrichten von davor sind Verlauf
        self._chat_sync: dict[int, tuple[datetime, bool]] = {}
        self._backlog: dict[int, list[p.ChatMessage]] = {}   # nachgeholte Eltern-Nachrichten je Kind
        self._backlog_tasks: dict[int, asyncio.Task] = {}
        self._update_task: asyncio.Task | None = None
        self._update_at: float | None = None
        # USB-Datenträger: zuletzt gesehene Geräte, gesperrte Geräte je User (für „Freigabe anfragen“)
        self._usb_seen: set[tuple] | None = None
        self._usb_hinted: dict[str, set[tuple]] = {}   # je Kind: schon gemeldete Datenträger
        self._usb_recent: dict[str, dict[str, t.BlockedItem]] = {}

    # ---------- Plattform ----------

    def clock(self) -> float:
        raise NotImplementedError

    def is_admin_user(self, user: str) -> bool:
        raise NotImplementedError

    def local_users(self) -> list[p.LocalUser]:
        raise NotImplementedError

    # ---------- Hilfen ----------

    def now_local(self) -> datetime:
        tz = self.policy.timezone if self.policy else DEFAULT_TZ
        return datetime.now(ZoneInfo(tz))

    @property
    def online(self) -> bool:
        return self.conn is not None and self.conn.connected

    def users_of(self, child_id: int) -> list[str]:
        return [u for u, c in (self.policy.users.items() if self.policy else []) if c == child_id]

    def decisions(self, now: datetime) -> dict[str, Decision]:
        """Entscheidung je zugeordnetem User (nicht zugeordnete fehlen -> nie eingeschränkt)."""
        if self.policy is None:
            return {}
        children = {c.id: c for c in self.policy.children}
        out = {}
        for user, child_id in self.policy.users.items():
            child = children.get(child_id)
            if child is None:
                continue
            if self.is_admin_user(user):  # Grundregel: Admin-Accounts nie einschränken
                if user not in self._admin_warned:
                    log.warning("%s ist %s – Zuordnung zu Kind %s wird ignoriert", user, self.admin_text, child_id)
                    self._admin_warned.add(user)
                continue
            same_child = [u for u, c in self.policy.users.items() if c == child_id]
            used = self.usage.used_seconds(child_id, same_child, now.date())
            # Familienpause mit erlaubten Programmen: Zeitregeln gelten weiter, statt der Sperre greift ``pause``.
            # Kann der Agent sie nicht durchsetzen oder ist nichts erlaubt, bleibt es bei der vollen Sperre.
            pause = (child.lock_free_apps and is_locked(child, now) and self.pause_ready()
                     and bool(self.pause_keys(user, now.date())))
            if pause:
                out[user] = replace(evaluate(child.model_copy(update={"locked": False}), now, used), pause=True)
            else:
                out[user] = evaluate(child, now, used)
        return out

    def pause_ready(self) -> bool:
        """Kann die Programmkontrolle gerade Programme schließen (Basisliste bzw. Katalog geladen)?"""
        return False

    def pause_keys(self, user: str, day) -> set[str]:
        """In der Familienpause erlaubte Programme: „Zählt nicht“, im Modus „Sperren“ nur, wenn auch freigegeben."""
        keys = self.free_keys(user)
        child = self.child_of(user)
        if child is not None and child.program_mode == "enforce":
            keys &= set(child.programs_on(day))
        return keys

    @property
    def pause_users(self) -> set[str]:
        """User, bei denen gerade nur die in der Pause erlaubten Programme laufen dürfen."""
        return self.pause.active

    def is_game(self, key: str, user: str | None = None) -> bool:
        """Spiel: erkanntes Spiel (``game:``), Katalog-App der Kategorie „Game“ oder von den Eltern für das Kind
        des Users als Spiel markiert (``ChildPolicy.game_apps``)."""
        if key.startswith("game:") or key in self.game_keys:
            return True
        if user is None or self.policy is None or user not in self.policy.users:
            return False
        child = next((c for c in self.policy.children if c.id == self.policy.users[user]), None)
        return child is not None and key in child.game_apps

    def free_keys(self, user: str) -> set[str]:
        """„Zählt nicht“-Programme für das Kind von ``user``. Der Agent prüft selbst nach: nie Spiele, Browser,
        Terminals, Dateimanager, Launcher (Schlüssel oder Kategorie laut eigenem Katalog) – auch wenn die Policy
        sie nennt (veralteter oder manipulierter Server)."""
        if self.policy is None or user not in self.policy.users:
            return set()
        child = next((c for c in self.policy.children if c.id == self.policy.users[user]), None)
        if child is None or not child.free_apps:
            return set()
        cats = {a.key: a.categories for a in self.apps}
        return {k for k in child.free_apps if not never_free(k, cats.get(k, ())) and not self.is_game(k, user)}

    def game_remaining(self, user: str, day) -> int | None:
        """Restspielzeit (Sekunden) heute, ``None`` = kein Spiele-Limit."""
        child_id = self.policy.users[user]
        child = next(c for c in self.policy.children if c.id == child_id)
        limit = game_limit(child, day)
        if limit is None:
            return None
        return limit - self.usage.used_game_seconds(child_id, self.users_of(child_id), day)

    def game_hard(self, user: str, day) -> int | None:
        """Restspielzeit bis zum Schließen der Spiele (Vertrauensmodus: bis zur Notbremse, ``None`` = nie)."""
        return hard_seconds(self.child_of(user), self.game_remaining(user, day))

    # ---------- Limits je Programm/Kategorie ----------

    def child_of(self, user: str) -> p.ChildPolicy | None:
        if self.policy is None or user not in self.policy.users:
            return None
        return next((c for c in self.policy.children if c.id == self.policy.users[user]), None)

    def app_limits(self, user: str) -> list[p.AppLimit]:
        child = self.child_of(user)
        return list(child.app_limits) if child else []

    def limit_matcher(self, user: str, norm=lambda k: k):
        """``match(app_key, exe)`` -> Limits des Kindes von ``user``, zu denen ein Prozess gehört (``None`` = keine
        Limits). Kategorien laut eigenem Katalog."""
        limits = self.app_limits(user)
        if not limits:
            return None
        return al.matcher([lim.key for lim in limits], {a.key: a.categories for a in self.apps}, norm)

    def limit_label(self, lim: p.AppLimit):
        """Name des Limits in der aktuellen Sprache (aufrufen innerhalb von ``i18n.use``)."""
        def label(_user: str = "") -> str:
            if al.is_category(lim.key):
                return _(al.category_label(lim.key))
            return lim.name or lim.key.split(":", 1)[-1].replace("\\", "/").rsplit("/", 1)[-1]
        return label

    def limit_remaining(self, user: str, day, lim: p.AppLimit) -> int:
        child_id = self.policy.users[user]
        return lim.minutes * 60 - self.usage.used_limit_seconds(child_id, self.users_of(child_id), day, lim.key)

    def limit_hard(self, user: str, day, lim: p.AppLimit) -> int | None:
        return hard_seconds(self.child_of(user), self.limit_remaining(user, day, lim))

    async def enforce_limits(self, user: str, uid: int, day, running: set[str],
                             processes: dict[str, list[tuple[int, int]]]) -> None:
        """Limits je Programm/Kategorie für einen User mit erlaubter Sitzung: Vorwarnung bzw. passende Prozesse
        schließen. ``running`` = Limits mit laufendem Programm, ``processes`` = Prozesse je Limit."""
        for lim in self.app_limits(user):
            remaining = self.limit_hard(user, day, lim)
            await self.applimits.step(lim.key, self.limit_label(lim), user, uid, day, remaining, lim.key in running,
                                      processes.get(lim.key, []) if remaining is not None and remaining <= 0 else [])

    async def trust_limits(self, user: str, uid: int, day, gaming: bool, running: set[str]) -> None:
        """Vertrauensmodus: Hinweise zu Spielzeit und Limits je Programm (nur solange gespielt bzw. das Programm
        läuft). Die Bildschirmzeit übernimmt der Enforcer."""
        child = self.child_of(user)
        if child is None or not child.trust_mode:
            return
        notes = self.enforcer.trust
        if (rem := self.game_remaining(user, day)) is not None:
            await notes.step(user, uid, day, trust.GAMES, rem, gaming, trust.GameTexts(),
                             on_action=self.open_game_request_dialog)
        for lim in self.app_limits(user):
            await notes.step(user, uid, day, lim.key, self.limit_remaining(user, day, lim), lim.key in running,
                             trust.AppTexts(self.limit_label(lim)))

    def tray_limits(self, user: str, day) -> list[t.TrayLimit]:
        out = []
        with i18n.use(self.lang_of(user)):
            for lim in self.app_limits(user):
                used = lim.minutes * 60 - self.limit_remaining(user, day, lim)
                out.append(t.TrayLimit(name=self.limit_label(lim)(), minutes=lim.minutes, used_seconds=max(0, used)))
        return out

    # ---------- USB-Datenträger ----------

    def usb_blocked(self) -> set[str]:
        """Zugeordnete Nicht-Admins, deren Kind USB-Datenträger gesperrt hat."""
        if self.policy is None:
            return set()
        return {u for u in self.decisions(self.now_local()) if (c := self.child_of(u)) is not None and c.usb_block}

    def usb_allowed(self) -> set[str]:
        return set(self.policy.usb_allowed or []) if self.policy else set()

    def usb_label(self, d: p.MediaDevice) -> str:
        name = " ".join(x for x in (d.vendor, d.model) if x).strip()
        if name:
            return name
        return {"card": _("Speicherkarte"), "optical": _("CD/DVD"), "phone": _("Handy/Kamera")}.get(
            d.kind, _("USB-Datenträger"))

    async def usb_seen(self, devices: list[p.MediaDevice], sessions: dict[str, int]) -> None:
        """Angeschlossene Datenträger: neue, nicht erlaubte melden die gesperrten Kinder mit Sitzung (``sessions``:
        User -> UID) – mit „Freigabe anfragen“, wenn das Gerät eindeutig ist und der Server Datenträger kennt.
        Geänderte Liste an den Server melden."""
        idents = {(d.serial, d.kind, d.vendor, d.model) for d in devices}
        first, prev = self._usb_seen is None, self._usb_seen or set()
        self._usb_seen = idents
        if idents != prev and self.online and self.policy is not None and self.policy.usb_allowed is not None:
            await self.conn.send(p.MediaReport(devices=[d for d in devices if d.serial][:50]))
        blocked, allowed = self.usb_blocked(), self.usb_allowed()
        # Gemeldet wird je Kind einmal je Gerät – auch, wenn die Sperre erst eingeschaltet wird, während es steckt.
        # Abgezogene Geräte und nicht (mehr) gesperrte Kinder fallen heraus; beim Start nichts melden, was schon steckte.
        hinted = {u: (self._usb_hinted.get(u, set()) & idents) if not first else set(idents)
                  for u in sessions if u in blocked}
        prev_hinted, self._usb_hinted = self._usb_hinted, hinted
        if first:
            return
        can_ask = self.policy is not None and self.policy.usb_allowed is not None
        for d in devices:
            ident = (d.serial, d.kind, d.vendor, d.model)
            if d.serial and d.serial in allowed:
                continue
            for user, uid in sessions.items():
                if user not in blocked or ident in prev_hinted.get(user, set()):
                    continue
                hinted[user].add(ident)
                key = f"usb:{d.serial}" if d.serial else None
                with i18n.use(self.lang_of(user)):
                    name = self.usb_label(d)
                    if key and can_ask:
                        self._usb_recent.setdefault(user, {})[key] = t.BlockedItem(
                            access_kind="usb", key=key, name=name, last_at=datetime.now(UTC))
                        body = _("„{name}“ ist gesperrt. Du kannst deine Eltern um Freigabe bitten.").format(name=name)
                    else:
                        body = _("„{name}“ ist gesperrt und kann nicht einzeln freigegeben werden.").format(name=name)
                    title, action = _("Datenträger gesperrt"), _("Freigabe anfragen")
                log.info("Datenträger %s (%s) für %s gesperrt", name, d.serial or "ohne Seriennummer", user)
                if key and can_ask:
                    await self.desktop.notify(user, uid, title, body, on_action=lambda u, k=key: self.open_access_dialog(u, k),
                                              action=action)
                else:
                    await self.desktop.notify(user, uid, title, body)

    # ---------- Takt ----------

    async def tick_once(self) -> None:
        sessions = await self.logind.sessions()
        self._sessions = sessions
        now = self.now_local()
        decisions = self.decisions(now)  # nur zugeordnete Nicht-Admins
        counting = {s.user for s in sessions if s.counts and s.user in decisions}
        # „Zählt nicht“: läuft (seit dem letzten Takt) nur Ausgenommenes, verbraucht der Takt keine Bildschirmzeit –
        # in der Familienpause steht die Zeit ganz
        delta = self.usage.tick(counting - self.free_now - self.pause_users, now.date())
        await self._after_count(now, counting, delta)
        # Login-Sperre sofort (auch mit gecachter Policy) – sonst wäre direkt nach dem Booten
        # kurz eine Anmeldung möglich. Gilt auch ohne laufende Sitzung.
        self.loginlock.update({u for u, d in decisions.items() if not d.allowed})
        await self._maintain()
        if self._synced or self.clock() - self._started >= STARTUP_SYNC:
            await self.enforcer.step(now.date(), sessions, decisions)
            grace = {u: c.lock_grace_seconds for u, d in decisions.items() if d.pause and (c := self.child_of(u))}
            if await self.pause.step(sessions, decisions, grace):
                await self._pause_changed()
            await self._enforce_more(now.date(), sessions, decisions)
        await self.tray.push_states(self.clock())
        self._ticks += 1
        if self._ticks % SAVE_EVERY == 0:
            self.usage.prune(now.date())
            self.usage.save()
            self._save_more(now.date())

    async def _after_count(self, now: datetime, counting: set[str], delta: float) -> None:
        """Nach dem Zählen (Linux: Programmzeit, gesperrte Domains, Tageswechsel)."""

    async def _maintain(self) -> None:
        """Nach der Login-Sperre (Linux: Mounts, Desktop-Verknüpfungen, GNOME-Suche)."""

    async def _pause_changed(self) -> None:
        """``pause_users`` geändert: Programmkontrolle sofort neu anwenden."""

    async def _enforce_more(self, day, sessions, decisions: dict[str, Decision]) -> None:
        """Nach dem Enforcer (Linux: Spiele-Limit, Programmkontrolle)."""

    def _save_more(self, day) -> None:
        """Beim regelmäßigen Speichern (Linux: Programmzeit)."""

    async def _tick_loop(self) -> None:
        ready = False
        while True:
            try:
                await self.tick_once()
            except Exception:
                log.exception("Fehler im Takt")
            if not ready:
                ready = True
                self._ready()
            await asyncio.sleep(TICK)

    def _ready(self) -> None:
        """Nach dem ersten Takt (Sperrliste geschrieben)."""

    async def _report_loop(self) -> None:
        while True:
            await asyncio.sleep(REPORT_EVERY)
            await self.send_usage()
            await self._report_more()

    async def _report_more(self) -> None:
        """Jede Minute nach dem Nutzungsbericht (Integrität, Programme …)."""

    async def send_usage(self) -> None:
        if self.conn is None or not self.conn.connected:
            return
        today = self.now_local().date()
        entries = [p.UsageEntry(username=u, day=d, seconds=s, game_seconds=g,
                                limit_seconds=self.usage.limit_entries(u, d))
                   for u, d, s, g in self.usage.report_entries(today)]
        if entries:
            await self.conn.send(p.UsageReport(entries=entries))
        if (apps := self._app_usage_report(today)) is not None:
            await self.conn.send(apps)

    def _app_usage_report(self, today) -> p.AppUsageReport | None:
        return None

    # ---------- Server-Ereignisse ----------

    async def on_connected(self, conn: Connection) -> None:
        await conn.send(p.ReportUsers(users=self.local_users()))
        await conn.send(p.ReportApps(apps=self.apps))
        await self.send_usage()
        await self.flush_outbox()
        await self._connected_more(conn)
        self._integrity = None  # nach Verbindungsaufbau immer melden
        await self.check_integrity()

    async def _connected_more(self, conn: Connection) -> None:
        pass

    async def check_integrity(self) -> None:
        pass

    async def report_integrity(self, checks: list[p.IntegrityCheck]) -> None:
        """Bei Änderung melden (fehlschlagende Prüfungen ins Log)."""
        if checks != self._integrity:
            for c in checks:
                if not c.ok:
                    log.error("Integrität verletzt: %s – %s", c.label, c.detail)
            if self.online and await self.conn.send(p.IntegrityReport(checks=checks)):
                self._integrity = checks

    async def flush_outbox(self) -> None:
        """Gepufferte Nachrichten/Anfragen senden; der Server ist idempotent (client_msg_id)."""
        if not self.online:
            return
        for item in list(self.outbox.items.values()):
            await self.conn.send(item)

    async def sync_chat(self) -> None:
        """Verlauf je Kind ab der höchsten bekannten Nachricht nachholen."""
        if not (self.online and self.policy):
            return
        for child_id in sorted(set(self.policy.users.values())):
            users = self.users_of(child_id)
            self._chat_sync[child_id] = (datetime.now(UTC), not self.chat.has_history(child_id))
            await self.conn.send(p.ChatSync(username=users[0], after_id=self.chat.sync_after(child_id)))

    async def on_message(self, msg) -> None:
        if isinstance(msg, p.Policy):
            self.policy = msg
            self._synced = True
            await self._policy_applied()
            store.save(store.POLICY_FILE, msg.model_dump(mode="json"))
            log.info("Policy %s übernommen (%d zugeordnete User)", msg.version, len(msg.users))
            await self.conn.send(p.PolicyAck(version=msg.version))
            await self.sync_chat()
        elif isinstance(msg, p.Ack):
            item = self.outbox.remove(msg.client_msg_id)
            if not msg.ok:
                log.warning("Server verwirft Nachricht %s: %s", msg.client_msg_id, msg.error)
                if msg.error == "chore_unavailable" and item is not None:
                    with i18n.use(self.lang_of(item.username)):
                        text = _("Diese Aufgabe kannst du gerade nicht melden – sie ist schon gemeldet oder nicht "
                                 "mehr vorhanden.")
                    await self.tray.send_to_user(item.username, t.TrayError(message=text))
                if msg.error == p.ACK_RATE_LIMITED and item is not None:
                    with i18n.use(self.lang_of(item.username)):
                        text = _("Zu viele Nachrichten in kurzer Zeit – deine letzte Nachricht wurde nicht "
                                 "zugestellt. Bitte kurz warten und dann erneut senden.")
                    await self.tray.send_to_user(item.username, t.TrayError(message=text))
        elif isinstance(msg, p.ChatMessage):
            await self.on_chat_message(msg)
        elif isinstance(msg, p.UsageUpdate):
            self.usage.others[(msg.child_id, msg.day.isoformat())] = msg.others_seconds
            self.usage.others_games[(msg.child_id, msg.day.isoformat())] = msg.others_game_seconds
            self.usage.others_limits[(msg.child_id, msg.day.isoformat())] = dict(msg.others_limit_seconds)
            self.usage.switch[(msg.child_id, msg.day.isoformat())] = msg.switch_seconds
        elif isinstance(msg, p.Ping):
            await self.conn.send(p.Pong())
        elif isinstance(msg, p.UpdateNow):
            self.request_update()

    # ---------- Update auf Knopfdruck ----------
    # Der Server löst nur aus; was installiert wird, bestimmt die Plattform (``_self_update``).

    FEATURES: tuple[str, ...] = ()   # an den Server gemeldete Fähigkeiten (hello)

    def request_update(self) -> None:
        if p.FEATURE_SELF_UPDATE not in self.FEATURES:
            return
        if self._update_task is not None and not self._update_task.done():
            log.info("Update läuft bereits")
            return
        now = self.clock()
        if self._update_at is not None and now - self._update_at < UPDATE_DEBOUNCE:
            log.info("Update gerade erst angestoßen – ignoriert")
            return
        self._update_at = now
        self._update_task = asyncio.create_task(self._run_update())

    async def _run_update(self) -> None:
        await self.conn.send(p.UpdateStatus(state="running"))
        try:
            state, detail = await self._self_update()
        except Exception as e:   # nie den Agenten stören
            log.exception("Update fehlgeschlagen")
            state, detail = "failed", str(e)
        log.info("Update auf Knopfdruck: %s %s", state, detail)
        if state != "running":
            await self.conn.send(p.UpdateStatus(state=state, detail=detail[:300]))

    async def _self_update(self) -> tuple[str, str]:
        """Plattform: Update ausführen; Rückgabe (``running``|``failed``|``current``, Meldung)."""
        return "failed", "nicht unterstützt"

    async def _policy_applied(self) -> None:
        """Neue Policy übernommen, vor dem Speichern (Linux: Programme, Mounts, Website-Filter)."""

    # ---------- Chat ----------

    async def on_chat_message(self, msg: p.ChatMessage) -> None:
        prev = self.chat.previous(msg)
        change = self.chat.upsert(msg)
        if change is None:
            return
        self.chat.save()
        for user in self.users_of(msg.child_id):
            await self.tray.send_to_user(user, t.TrayChatMessage(message=msg))
        if change == NEW and self._is_backlog(msg):
            # Verlauf aus dem Abgleich: beim ersten Abgleich still, sonst eine Sammelmeldung statt einer Flut
            first = self._chat_sync[msg.child_id][1]
            if not first and not msg.from_child:
                self._queue_backlog(msg)
            return
        await self._notify_chat(msg, prev, change)

    def _is_backlog(self, msg: p.ChatMessage) -> bool:
        """Nachricht entstand vor der letzten Verlaufsanfrage für ihr Kind (kommt also aus dem Abgleich)."""
        sync = self._chat_sync.get(msg.child_id)
        if sync is None:
            return False
        created = msg.created_at if msg.created_at.tzinfo else msg.created_at.replace(tzinfo=UTC)
        return created <= sync[0]

    def _queue_backlog(self, msg: p.ChatMessage) -> None:
        self._backlog.setdefault(msg.child_id, []).append(msg)
        if task := self._backlog_tasks.get(msg.child_id):
            task.cancel()
        self._backlog_tasks[msg.child_id] = asyncio.get_running_loop().create_task(
            self._flush_backlog(msg.child_id))

    async def _flush_backlog(self, child_id: int) -> None:
        await asyncio.sleep(BACKLOG_SETTLE)
        self._backlog_tasks.pop(child_id, None)
        msgs = self._backlog.pop(child_id, [])
        if len(msgs) == 1:
            await self._notify_chat(msgs[0], None, NEW)
        elif msgs:
            await self._notify_users(child_id, lambda: (
                ngettext("{n} neue Nachricht", "{n} neue Nachrichten", len(msgs)).format(n=len(msgs)),
                _("Von {name}. Öffne den Chat, um sie zu lesen.").format(name=msgs[-1].sender_name)))

    async def _notify_chat(self, msg: p.ChatMessage, prev: p.ChatMessage | None, change: str) -> None:
        decided = prev is not None and prev.status == "pending" and (
            msg.status in ("approved", "rejected") or (msg.status == "expired" and msg.kind == "chore_done"))
        kinds = ("extension_request", "access_request", "chore_done")
        if not ((change == NEW and not msg.from_child) or (decided and msg.kind in kinds)):
            return
        await self._notify_users(msg.child_id, lambda: _chat_texts(msg, change))

    async def _notify_users(self, child_id: int, texts) -> None:
        """Benachrichtigung an die angemeldeten User des Kindes; ``texts()`` liefert (Titel, Text)."""
        users = set(self.users_of(child_id))
        for s in self._sessions:
            if s.is_user_session and s.user in users:
                with i18n.use(self.lang_of(s.user)):   # Sprache der Sitzung dieses Kindes
                    title, body = texts()
                await self.desktop.notify(s.user, s.uid, title, body)
                users.discard(s.user)  # je User nur einmal

    async def open_request_dialog(self, user: str, target: str = "screen") -> None:
        """Klick auf „Verlängerung anfordern“ in einer Warnung."""
        if not await self.tray.send_to_user(user, t.TrayOpenRequestDialog(target=target)):
            log.info("Verlängerung angefordert, aber keine Tray-App von %s verbunden", user)

    async def open_game_request_dialog(self, user: str) -> None:
        """Klick auf „Mehr Spielzeit anfragen“ in einer Spielzeit-Warnung."""
        await self.open_request_dialog(user, "games")

    def lang_of(self, user: str) -> str:
        return self.langs.lang_of(user)

    # ---------- Tray-Schnittstelle (für den Tray-Server) ----------

    def tray_state(self, user: str) -> t.TrayState:
        now = self.now_local()
        d = self.decisions(now).get(user)
        if d is None:
            paused = bool(self.policy and self.policy.paused and user in self.policy.paused_users)
            return t.TrayState(restricted=False, online=self.online, paused=paused)
        child_id = self.policy.users[user]
        child = next(c for c in self.policy.children if c.id == child_id)
        quota, start, end = day_limits(child, now.date())
        same = self.users_of(child_id)
        soft = d.soft_seconds
        game_left = self.game_remaining(user, now.date()) if child.trust_mode else None
        return t.TrayState(
            restricted=True, child_name=child.name, allowed=d.allowed,
            remaining_seconds=d.remaining_seconds if soft is None else max(0, min(soft, d.remaining_seconds)),
            reason=d.reason, trust=child.trust_mode, over_seconds=max(0, -soft) if soft is not None else 0,
            game_over_seconds=max(0, -game_left) if game_left is not None else 0,
            used_seconds=self.usage.used_seconds(child_id, same, now.date()),
            allowed_minutes=quota // 60, window_start=start, window_end=end,
            online=self.online, pending_outbox=self.outbox.pending_for(same),
            game_limit_minutes=None if (gl := game_limit(child, now.date())) is None else gl // 60,
            game_used_seconds=self.usage.used_game_seconds(child_id, same, now.date()),
            switch_seconds=self.usage.switch_seconds(child_id, now.date()),
            logout_in_seconds=self.logout_in(user), gaming=user in getattr(self, "gaming", set()),
            block=d.block, blocks=blocks_on(child, now.date()), until=d.until, free=user in self.free_now or user in self.pause_users,
            family_pause=d.pause, family_pause_until=child.locked_until if d.pause else None,
            limits=self.tray_limits(user, now.date()), chores=self.tray_chores(child, now.date()),
            chores_left_minutes=child.chore_left_minutes if child.chore_day == now.date() else None)

    def tray_chores(self, child: p.ChildPolicy, day) -> list[t.TrayChore]:
        """Aufgaben des Kindes; nicht meldbar, wenn heute (einmalig: überhaupt) schon offen oder bestätigt – laut
        Policy plus noch nicht zugestellte Meldungen der Warteschlange."""
        queued: dict[int, int] = {}
        for i in self.outbox.items.values():
            if isinstance(i, p.ChoreDone) and self.policy.users.get(i.username) == child.id:
                queued[i.chore_id] = queued.get(i.chore_id, 0) + 1
        out = []
        for c in child.chores:
            used = (c.used if child.chore_day == day or not c.per_day else 0) + queued.get(c.id, 0)
            out.append(t.TrayChore(id=c.id, name=c.name, minutes=c.minutes, games=c.games, once=not c.per_day,
                                   available=used < (c.per_day or 1)))
        return out

    def logout_in(self, user: str) -> int | None:
        """Sekunden bis zur Abmeldung (laufender Countdown), sonst ``None``."""
        deadline = self.enforcer.deadline.get(user)
        return None if deadline is None else max(0, round(deadline - self.enforcer.clock()))

    async def tray_action(self, user: str, action_id: str) -> None:
        """Klick auf den Knopf einer Benachrichtigung, die die Tray-App angezeigt hat (Windows)."""
        handler = getattr(self.desktop, "action", None)
        if handler is not None:
            await handler(user, action_id)

    def tray_history(self, user: str) -> list[p.ChatMessage]:
        return self.chat.history(self.policy.users[user]) if self.policy and user in self.policy.users else []

    def outbox_full(self, user: str) -> bool:
        """Höchstens ``OUTBOX_MAX_PER_USER`` ungesendete Nachrichten/Anfragen je Benutzer."""
        return self.outbox.pending_for([user]) >= OUTBOX_MAX_PER_USER

    async def tray_chat_send(self, user: str, body: str) -> bool:
        self.outbox.add(p.ChatSend(client_msg_id=new_client_msg_id(), username=user, body=body.strip()))
        await self.flush_outbox()
        return self.online

    async def tray_request(self, user: str, req: t.TrayExtensionRequest) -> bool:
        self.outbox.add(p.ExtensionRequest(
            client_msg_id=new_client_msg_id(), username=user, day=self.now_local().date(),
            minutes=req.minutes, window_end=None if req.target == "games" else req.window_end,
            reason=req.reason.strip(), target=req.target))
        await self.flush_outbox()
        return self.online

    async def tray_chore(self, user: str, chore_id: int, note: str) -> tuple[bool, str]:
        """Aufgabe als erledigt melden. Rückgabe (online, Fehlertext)."""
        if self.policy is None or user not in self.policy.users:
            return self.online, ""
        child = next(c for c in self.policy.children if c.id == self.policy.users[user])
        chore = next((c for c in self.tray_chores(child, self.now_local().date()) if c.id == chore_id), None)
        with i18n.use(self.lang_of(user)):
            if chore is None:
                return self.online, _("Diese Aufgabe gibt es nicht mehr.")
            if not chore.available:
                return self.online, _("Schon gemeldet – warte auf die Antwort deiner Eltern.")
        self.outbox.add(p.ChoreDone(client_msg_id=new_client_msg_id(), username=user, chore_id=chore_id,
                                    day=self.now_local().date(), note=note.strip()[:p.MAX_CHORE_NOTE]))
        await self.flush_outbox()
        return self.online, ""

    def _blocked_items(self, user: str) -> dict[str, t.BlockedItem]:
        """Kürzlich Gesperrtes aller Benutzer desselben Kindes (Websites laufen unter einem User),
        mit Status „schon angefragt“."""
        child_id = self.policy.users[user]
        out: dict[str, t.BlockedItem] = {}
        for u in self.users_of(child_id):
            for item in [*self.programs.recent_items(u), *self._usb_recent.get(u, {}).values()]:
                if item.key not in out or item.last_at > out[item.key].last_at:
                    out[item.key] = item
        pending = {m.access_key for m in self.chat.history(child_id)
                   if m.kind == "access_request" and m.status == "pending"}
        pending |= {i.key for i in self.outbox.items.values()
                    if isinstance(i, p.AccessRequest) and self.policy.users.get(i.username) == child_id}
        with i18n.use(self.lang_of(user)):   # Programmnamen in der Sprache des Kindes
            return {k: i.model_copy(update={"pending": k in pending, "name": self.programs.display_name(k, i.name)})
                    for k, i in out.items()}

    def tray_blocked(self, user: str) -> t.TrayBlocked:
        items = sorted(self._blocked_items(user).values(), key=lambda i: i.last_at, reverse=True)
        return t.TrayBlocked(items=items)

    async def open_access_dialog(self, user: str, key: str) -> None:
        """Klick auf „Freigabe anfragen“ in der Sperr-Benachrichtigung."""
        if self.policy is None or user not in self.policy.users:
            return
        item = self._blocked_items(user).get(key)
        if item is None or not await self.tray.send_to_user(user, t.TrayOpenAccessDialog(item=item)):
            log.info("Freigabe angefragt, aber keine Tray-App von %s verbunden", user)

    async def tray_access(self, user: str, key: str, reason: str) -> tuple[bool, str]:
        """Freigabe anfragen (nur für kürzlich Gesperrtes; Name/Art aus der eigenen Liste).
        Rückgabe (online, Fehlertext)."""
        item = self._blocked_items(user).get(key)
        with i18n.use(self.lang_of(user)):
            if item is None:
                return self.online, _("Dieser Eintrag ist nicht (mehr) in der Liste der Sperren.")
            if item.pending:
                return self.online, _("Schon angefragt – warte auf die Antwort deiner Eltern.")
        self.outbox.add(p.AccessRequest(client_msg_id=new_client_msg_id(), username=user,
                                        access_kind=item.access_kind, key=item.key, name=item.name[:255],
                                        reason=reason.strip()))
        await self.flush_outbox()
        return self.online, ""

    # ---------- Lauf ----------

    async def _startup(self) -> None:
        """Vor dem ersten Takt (Linux: Apps, Basisliste, Mounts, Website-Filter, Prozess-Events)."""

    async def _shutdown(self) -> None:
        pass

    async def run(self) -> None:
        if self.conn is None:
            log.warning("Gerät nicht gekoppelt – nur gecachte Policy wird durchgesetzt")
        if self.policy is None:
            log.warning("Keine Policy vorhanden – niemand wird eingeschränkt")
        await self._startup()
        try:
            await self.tray.start()
        except OSError:
            log.exception("Tray-Verbindung nicht verfügbar – Durchsetzung läuft ohne Tray weiter")
        tasks = [asyncio.create_task(self._tick_loop())]
        if self.conn is not None:
            tasks += [asyncio.create_task(self.conn.run_forever()),
                      asyncio.create_task(self._report_loop())]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await self.tray.stop()
            await self._shutdown()
            self.usage.save()
