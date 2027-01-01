"""Unix-Socket für die Tray-App. Identität ausschließlich über SO_PEERCRED."""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import struct
from pathlib import Path

from pydantic import BaseModel, ValidationError

from kidctl_common import tray as t

from kidctl_common import i18n
from kidctl_common.i18n import _

log = logging.getLogger("kidctl.tray")

MAX_LINE = 64 * 1024
STATE_REFRESH = 30.0  # Sekunden: Zustand spätestens so oft senden (Restzeit-Anzeige)
SEND_TIMEOUT = 2.0    # Sekunden: so lange darf ein Client beim Senden bremsen, sonst wird er getrennt
MAX_CLIENTS_PER_USER = 5   # Verbindungen je Benutzer (Tray-App, kurz doppelt beim Neustart); weitere werden abgewiesen


def peer_uid(sock: socket.socket) -> int:
    creds = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    _pid, uid, _gid = struct.unpack("3i", creds)
    return uid


class _Client:
    def __init__(self, user: str, writer: asyncio.StreamWriter) -> None:
        self.user = user
        self.writer = writer
        self.last_state: t.TrayState | None = None
        self.last_sent = 0.0
        self.tray_icon: bool | None = None
        self.dead = False   # nach Sende-Timeout abgebrochen: nichts mehr senden


class TrayServer:
    """``handler`` liefert ``tray_state(user)``, ``tray_history(user)`` und nimmt
    ``tray_chat_send(user, body)`` / ``tray_request(user, msg)`` entgegen."""

    def __init__(self, handler, path: str | None = None) -> None:
        self.handler = handler
        if path is None:
            from . import loginlock   # nur Linux (grp/pwd)
            path = loginlock.RUN_DIR / "tray.sock"
        self.path = Path(path)
        self.clients: set[_Client] = set()
        self._server: asyncio.base_events.Server | None = None

    async def start(self) -> None:
        self.path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if self.path.exists():
            self.path.unlink()
        self._server = await asyncio.start_unix_server(self._handle, path=str(self.path), limit=MAX_LINE)
        os.chmod(self.path, 0o666)  # jeder User darf verbinden – Berechtigung prüft SO_PEERCRED  # nosec B103
        log.info("Tray-Socket: %s", self.path)

    async def stop(self) -> None:
        if self._server:
            self._server.close()
        for c in list(self.clients):
            c.writer.close()

    # ---------- Senden ----------

    async def _send(self, client: _Client, msg: BaseModel) -> None:
        if client.dead:
            return
        try:
            client.writer.write(msg.model_dump_json().encode() + b"\n")
            await asyncio.wait_for(client.writer.drain(), SEND_TIMEOUT)
        except (ConnectionError, RuntimeError):
            self.clients.discard(client)
        except asyncio.TimeoutError:
            log.warning("Tray-Client von %s reagiert nicht, Verbindung getrennt", client.user)
            client.dead = True
            self.clients.discard(client)
            # abort statt close: close wartet, bis der Puffer geleert ist – das passiert bei diesem Client nie
            abort = getattr(getattr(client.writer, "transport", None), "abort", None)
            abort() if abort else client.writer.close()

    async def send_to_user(self, user: str, msg: BaseModel) -> int:
        targets = [c for c in self.clients if c.user == user]
        await asyncio.gather(*(self._send(c, msg) for c in targets))
        return len(targets)

    def tray_icons(self) -> dict[str, bool]:
        """User -> Tray-Symbol sichtbar (in mindestens einer verbundenen Tray-App); ohne Meldung kein Eintrag."""
        out: dict[str, bool] = {}
        for c in list(self.clients):
            if c.tray_icon is not None:
                out[c.user] = out.get(c.user, False) or c.tray_icon
        return out

    async def push_states(self, now: float) -> None:
        """Zustand an alle Clients – bei Änderung sofort, sonst alle ``STATE_REFRESH`` s. Gleichzeitig, damit
        langsame Clients den Takt zusammen höchstens einmal ``SEND_TIMEOUT`` aufhalten."""
        sends = []
        for c in list(self.clients):
            state = self.handler.tray_state(c.user)
            if state != c.last_state or now - c.last_sent >= STATE_REFRESH:
                c.last_state, c.last_sent = state, now
                sends.append(self._send(c, state))
        await asyncio.gather(*sends)

    # ---------- Empfang ----------

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        import pwd   # nur Linux

        try:
            uid = peer_uid(writer.get_extra_info("socket"))
            user = pwd.getpwuid(uid).pw_name
        except (OSError, KeyError):
            writer.close()
            return
        log.debug("Tray verbunden: %s (UID %s)", user, uid)
        await self.serve(user, reader, writer)

    async def serve(self, user: str, reader, writer) -> None:
        """Verbindung eines Users bedienen, dessen Identität das Betriebssystem bestätigt hat
        (``reader.readline()``, ``writer.write/drain/close`` wie bei asyncio-Streams)."""
        if sum(c.user == user for c in self.clients) >= MAX_CLIENTS_PER_USER:
            log.debug("Tray-Verbindung von %s abgewiesen: zu viele offen", user)
            writer.close()
            return
        client = _Client(user, writer)
        self.clients.add(client)
        try:
            while line := await reader.readline():
                try:
                    msg = t.tray_to_agent.validate_json(line)
                except ValidationError as e:
                    with i18n.use(self.handler.lang_of(client.user)):
                        text = _("ungültige Nachricht: {n} Fehler").format(n=e.error_count())
                    await self._send(client, t.TrayError(message=text))
                    continue
                await self._dispatch(client, msg)
        except (ConnectionError, asyncio.LimitOverrunError, ValueError):
            pass
        finally:
            self.clients.discard(client)
            writer.close()

    async def _dispatch(self, client: _Client, msg) -> None:
        user = client.user
        if isinstance(msg, t.TrayHello):
            client.tray_icon = msg.tray_icon
            state = self.handler.tray_state(user)
            client.last_state = state
            await self._send(client, state)
            if state.restricted:
                await self._send(client, t.TrayChat(messages=self.handler.tray_history(user)))
            return
        if isinstance(msg, t.TrayAction):
            await self.handler.tray_action(user, msg.id)
            return
        if not self.handler.tray_state(user).restricted:
            with i18n.use(self.handler.lang_of(user)):
                await self._send(client, t.TrayError(message=_("Dieser Benutzer ist keinem Kind zugeordnet.")))
            return
        if isinstance(msg, (t.TrayChatSend, t.TrayExtensionRequest, t.TrayAccessRequest, t.TrayChoreDone)) \
                and self.handler.outbox_full(user):
            with i18n.use(self.handler.lang_of(user)):
                await self._send(client, t.TrayError(
                    message=_("Zu viele Nachrichten warten noch auf den Versand. Bitte später erneut versuchen.")))
            return
        if isinstance(msg, t.TrayChatSend):
            online = await self.handler.tray_chat_send(user, msg.body)
            await self._send(client, t.TrayQueued(kind="chat_send", online=online))
        elif isinstance(msg, t.TrayExtensionRequest):
            if not msg.minutes and (msg.window_end is None or msg.target == "games"):
                with i18n.use(self.handler.lang_of(user)):
                    await self._send(client, t.TrayError(message=_("Bitte Minuten und/oder ein späteres Ende angeben.")))
                return
            online = await self.handler.tray_request(user, msg)
            await self._send(client, t.TrayQueued(kind="extension_request", online=online))
        elif isinstance(msg, t.TrayGetBlocked):
            await self._send(client, self.handler.tray_blocked(user))
        elif isinstance(msg, t.TrayChoreDone):
            online, error = await self.handler.tray_chore(user, msg.chore_id, msg.note)
            if error:
                await self._send(client, t.TrayError(message=error))
            else:
                await self._send(client, t.TrayQueued(kind="chore_done", online=online))
                await self._send(client, self.handler.tray_state(user))
        elif isinstance(msg, t.TrayAccessRequest):
            online, error = await self.handler.tray_access(user, msg.key, msg.reason)
            if error:
                await self._send(client, t.TrayError(message=error))
            else:
                await self._send(client, t.TrayQueued(kind="access_request", online=online))
                await self._send(client, self.handler.tray_blocked(user))
