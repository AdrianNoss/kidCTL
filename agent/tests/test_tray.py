"""Tray-Socket (SO_PEERCRED), Chat-Cache, Ausgangs-Warteschlange, Benachrichtigungen."""

import asyncio
import getpass
from datetime import datetime, time, timezone

from kidctl_common import protocol as p
from kidctl_common import tray as t

from kidctl_agent import chat as chat_mod
from kidctl_agent import loginlock, store
from kidctl_agent.agent import Agent
from kidctl_agent.logind import SessionInfo

ME = getpass.getuser()


class FakeLogind:
    async def sessions(self):
        return [SessionInfo(id="1", uid=1001, user=ME, session_class="user", active=True,
                            locked=False, state="active")]

    async def terminate(self, sid):
        pass


class FakeDesktop:
    def __init__(self):
        self.sent = []

    async def notify(self, user, uid, title, body, critical=False, on_action=None, action=None):
        self.sent.append((user, title, body))

    async def logout(self, user, uid, desktop=""):
        return True

    async def restart_display_manager(self):
        pass


class FakeConn:
    def __init__(self, connected=False):
        self.connected = connected
        self.sent = []

    async def send(self, msg):
        self.sent.append(msg)
        return True


def policy(user=ME):
    return p.Policy(version="v", timezone="Europe/Berlin", users={user: 1}, children=[p.ChildPolicy(
        id=1, name="Max", rules=[p.DayRule(weekday=d, quota_minutes=60, window_start=time(0),
                                          window_end=time(23, 59, 59)) for d in range(7)])])


def chat_msg(mid, from_child=False, kind="text", status=None, **kw):
    return p.ChatMessage(id=mid, child_id=1, from_child=from_child, sender_name="Mama" if not from_child else "Max",
                         kind=kind, body=f"Nachricht {mid}", created_at=datetime.now(timezone.utc),
                         status=status, **kw)


def make_agent(user=ME, connected=False):
    store.save(store.POLICY_FILE, policy(user).model_dump(mode="json"))
    desk = FakeDesktop()
    a = Agent(FakeLogind(), desk, None, tray_path=str(loginlock.RUN_DIR / "tray.sock"))
    a.conn = FakeConn(connected)
    return a, desk


class Client:
    def __init__(self, reader, writer):
        self.r, self.w = reader, writer

    async def send(self, msg):
        self.w.write(msg.model_dump_json().encode() + b"\n")
        await self.w.drain()

    async def recv(self, skip_state=False):
        while True:
            m = t.agent_to_tray.validate_json(await asyncio.wait_for(self.r.readline(), 3))
            if not (skip_state and isinstance(m, t.TrayState)):
                return m


async def connect(a):
    await a.tray.start()
    return Client(*await asyncio.open_unix_connection(str(a.tray.path)))


def test_hello_state_and_history():
    async def scenario():
        a, _ = make_agent()
        a.chat.upsert(chat_msg(5))
        c = await connect(a)
        await c.send(t.TrayHello())
        st = await c.recv()
        assert isinstance(st, t.TrayState) and st.restricted and st.child_name == "Max"
        assert st.allowed and st.allowed_minutes == 60 and st.remaining_seconds > 0
        hist = await c.recv()
        assert isinstance(hist, t.TrayChat) and [m.id for m in hist.messages] == [5]
        await a.tray.stop()
    asyncio.run(scenario())


def test_unmapped_user_gets_nothing():
    async def scenario():
        a, _ = make_agent(user="jemand-anderes")
        c = await connect(a)
        await c.send(t.TrayHello())
        st = await c.recv()
        assert st.restricted is False
        await c.send(t.TrayChatSend(body="hallo"))
        assert isinstance(await c.recv(), t.TrayError)
        assert a.outbox.items == {}
        await a.tray.stop()
    asyncio.run(scenario())


def test_send_queues_offline_and_flushes_on_connect():
    async def scenario():
        a, _ = make_agent(connected=False)
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv(), await c.recv()
        await c.send(t.TrayChatSend(body="  Darf ich noch?  "))
        q = await c.recv(skip_state=True)
        assert isinstance(q, t.TrayQueued) and q.online is False
        await c.send(t.TrayExtensionRequest(minutes=0, reason="x"))
        assert isinstance(await c.recv(skip_state=True), t.TrayError)  # weder Minuten noch Ende
        await c.send(t.TrayExtensionRequest(minutes=15, reason="Level fertig"))
        await c.recv(skip_state=True)
        assert len(a.outbox.items) == 2 and a.conn.sent == []
        # überlebt Neustart
        assert len(chat_mod.Outbox.load().items) == 2
        # Verbindung da -> alles senden; Ack entfernt
        a.conn.connected = True
        await a.flush_outbox()
        sent = a.conn.sent
        assert {type(m) for m in sent} == {p.ChatSend, p.ExtensionRequest}
        assert next(m for m in sent if isinstance(m, p.ChatSend)).body == "Darf ich noch?"
        req = next(m for m in sent if isinstance(m, p.ExtensionRequest))
        assert req.minutes == 15 and req.username == ME and req.day == a.now_local().date()
        for m in sent:
            await a.on_message(p.Ack(client_msg_id=m.client_msg_id, ok=True, message_id=1))
        assert a.outbox.items == {} and chat_mod.Outbox.load().items == {}
        await a.tray.stop()
    asyncio.run(scenario())


def test_rate_limited_ack_shows_hint_in_tray():
    """Server verwirft eine Nachricht wegen des Rate-Limits -> Hinweis an die Tray-App des Absenders."""
    async def scenario():
        a, _ = make_agent(connected=True)
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv(), await c.recv()
        await c.send(t.TrayChatSend(body="Hallo"))
        assert isinstance(await c.recv(skip_state=True), t.TrayQueued)
        sent = next(m for m in a.conn.sent if isinstance(m, p.ChatSend))
        await a.on_message(p.Ack(client_msg_id=sent.client_msg_id, ok=False, error=p.ACK_RATE_LIMITED))
        err = await c.recv(skip_state=True)
        assert isinstance(err, t.TrayError) and "Zu viele Nachrichten" in err.message
        assert a.outbox.items == {}
        # andere Ablehnungen und unbekannte IDs: kein Hinweis
        await a.on_message(p.Ack(client_msg_id="unbekannt1", ok=False, error=p.ACK_RATE_LIMITED))
        await a.on_message(p.Ack(client_msg_id="x" * 8, ok=False, error="user_not_mapped"))
        await c.send(t.TrayGetBlocked())
        assert isinstance(await c.recv(skip_state=True), t.TrayBlocked)
        await a.tray.stop()
    asyncio.run(scenario())


def test_chat_messages_pushed_and_notified():
    async def scenario():
        a, desk = make_agent(connected=True)
        await a.tick_once()  # Sitzungen bekannt
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv(), await c.recv()
        # Erster Abgleich (leerer Cache): an Tray, aber keine Benachrichtigungsflut
        await a.sync_chat()
        await a.on_message(chat_msg(1).model_copy(update={"created_at": datetime(2020, 1, 1, tzinfo=timezone.utc)}))
        assert (await c.recv(skip_state=True)).message.id == 1 and desk.sent == []
        # Neue Eltern-Nachricht -> Benachrichtigung
        await a.on_message(chat_msg(2))
        assert (await c.recv(skip_state=True)).message.id == 2
        assert desk.sent == [(ME, "Nachricht von Mama", "Nachricht 2")]
        # Eigene Nachricht vom Server zurück -> keine Benachrichtigung; Duplikat -> nichts
        await a.on_message(chat_msg(3, from_child=True))
        await a.on_message(chat_msg(3, from_child=True))
        assert len(desk.sent) == 1
        # Anfrage pending -> genehmigt -> Benachrichtigung mit Inhalt
        await a.on_message(chat_msg(4, from_child=True, kind="extension_request", status="pending"))
        await a.on_message(chat_msg(4, from_child=True, kind="extension_request", status="approved",
                                    approved_minutes=20, approved_window_end=time(21)))
        assert desk.sent[-1] == (ME, "Verlängerung genehmigt", "+20 Minuten und bis 21:00 Uhr")
        assert [m.id for m in chat_mod.ChatStore.load().history(1)] == [1, 2, 3, 4]
        await a.tray.stop()
    asyncio.run(scenario())


def test_chat_sync_after_policy_uses_max_id():
    async def scenario():
        a, _ = make_agent(connected=True)
        a.chat.upsert(chat_msg(7))
        await a.on_message(policy())
        sync = [m for m in a.conn.sent if isinstance(m, p.ChatSync)]
        assert sync == [p.ChatSync(username=ME, after_id=7)]
    asyncio.run(scenario())


def test_notification_action_opens_request_dialog():
    async def scenario():
        a, _ = make_agent()
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv(), await c.recv()
        await a.open_request_dialog(ME)
        assert isinstance(await c.recv(skip_state=True), t.TrayOpenRequestDialog)
        await a.tray.stop()
    asyncio.run(scenario())


def test_invalid_input_keeps_connection():
    async def scenario():
        a, _ = make_agent()
        c = await connect(a)
        c.w.write(b'{"type": "kaputt"}\n')
        await c.w.drain()
        assert isinstance(await c.recv(), t.TrayError)
        await c.send(t.TrayHello())
        assert isinstance(await c.recv(), t.TrayState)
        await a.tray.stop()
    asyncio.run(scenario())


class _StuckWriter:
    """Writer, dessen Empfänger nie liest: ``drain`` kehrt nie zurück."""

    def __init__(self):
        self.closed = False

    def write(self, data):
        pass

    async def drain(self):
        await asyncio.Event().wait()

    def close(self):
        self.closed = True


def test_push_states_does_not_hang_on_unread_client():
    from kidctl_agent import trayserver

    async def scenario():
        a, _ = make_agent()
        srv = a.tray
        stuck = trayserver._Client(ME, _StuckWriter())
        srv.clients.add(stuck)
        await asyncio.wait_for(srv.push_states(0.0), 3 * trayserver.SEND_TIMEOUT)
        assert stuck not in srv.clients and stuck.writer.closed
    asyncio.run(scenario())


def test_unread_client_is_aborted_not_waited_for():
    """Ein Client, der nie liest, wird sofort abgebrochen (``close`` würde auf den vollen Puffer warten); weitere
    Antworten an ihn kosten keine Wartezeit mehr."""
    import time

    from kidctl_agent import trayserver

    class Transport:
        aborted = False

        def abort(self):
            self.aborted = True

    async def scenario():
        a, _ = make_agent()
        srv = a.tray
        writer = _StuckWriter()
        writer.transport = Transport()
        stuck = trayserver._Client(ME, writer)
        srv.clients.add(stuck)
        await srv._send(stuck, t.TrayError(message="x"))
        assert writer.transport.aborted
        start = time.monotonic()
        await srv._send(stuck, t.TrayError(message="y"))
        assert time.monotonic() - start < 0.5
    asyncio.run(scenario())


def test_pipe_writer_closes_when_queue_full():
    from kidctl_agent.win import pipeserver as ps

    class FakeConn:
        closed = False

        def __init__(self):
            import queue
            self.out = queue.Queue(maxsize=ps.MAX_QUEUE)

        def close(self):
            self.closed = True

    conn = FakeConn()
    w = ps._PipeWriter(conn)
    for _ in range(ps.MAX_QUEUE):
        w.write(b"x")
    import pytest
    with pytest.raises(ConnectionError):
        w.write(b"x")
    assert conn.closed


def test_outbox_limited_per_user():
    from kidctl_agent import core

    async def scenario():
        a, _ = make_agent()
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv()
        await c.recv()
        for i in range(core.OUTBOX_MAX_PER_USER):
            await c.send(t.TrayChatSend(body=f"Hallo {i}"))
            assert isinstance(await c.recv(skip_state=True), t.TrayQueued)
        await c.send(t.TrayChatSend(body="eins zu viel"))
        assert isinstance(await c.recv(skip_state=True), t.TrayError)
        assert len(a.outbox.items) == core.OUTBOX_MAX_PER_USER
        await a.tray.stop()
    asyncio.run(scenario())


def test_state_reports_block_and_until(monkeypatch):
    from datetime import datetime as dt
    from zoneinfo import ZoneInfo

    from kidctl_agent import core as core_mod
    a, _ = make_agent()
    school = p.Block(start=time(8), end=time(13), name="Schule")
    a.policy = a.policy.model_copy(update={"children": [a.policy.children[0].model_copy(update={"rules": [
        r.model_copy(update={"window_start": time(7), "window_end": time(20), "blocks": [school]})
        for r in a.policy.children[0].rules]})]})
    now = [dt(2026, 10, 13, 9, 0, tzinfo=ZoneInfo("Europe/Berlin"))]
    monkeypatch.setattr(core_mod.AgentCore, "now_local", lambda self: now[0])
    st = a.tray_state(ME)
    assert not st.allowed and st.reason == "blocked" and st.block == school and st.blocks == [school]
    now[0] = now[0].replace(hour=7, minute=30)
    st = a.tray_state(ME)
    assert st.allowed and st.until == time(8)


def test_tray_icon_ignored_while_locked():
    """GNOME-Sperrbildschirm schaltet AppIndicator ab: „nicht sichtbar“ zählt nur entsperrt (und nach Wartezeit)."""
    from kidctl_agent.agent import TRAY_SETTLE
    a, _ = make_agent()
    reported = {ME: True}
    a.tray.tray_icons = lambda: dict(reported)

    def sessions(locked):
        a._sessions = [SessionInfo(id="1", uid=1001, user=ME, session_class="user", active=True, locked=locked,
                                   state="active")]
    sessions(False)
    assert a.tray_visible(0.0) == {}                              # gerade angemeldet: noch nichts gezählt
    assert a.tray_visible(TRAY_SETTLE) == {ME: True}
    sessions(True)
    reported[ME] = False                                          # Sperrbildschirm: Erweiterung aus
    assert a.tray_visible(TRAY_SETTLE + 30) == {ME: True}
    sessions(False)                                               # entsperrt, Tray-App meldet noch den alten Wert
    assert a.tray_visible(TRAY_SETTLE + 40) == {ME: True}
    assert a.tray_visible(2 * TRAY_SETTLE + 40) == {ME: False}    # weiter unsichtbar: zählt jetzt


def test_connections_per_user_limited():
    from kidctl_agent import trayserver

    async def scenario():
        a, _ = make_agent()
        clients = [await connect(a)]
        for _i in range(trayserver.MAX_CLIENTS_PER_USER - 1):
            clients.append(Client(*await asyncio.open_unix_connection(str(a.tray.path))))
        for c in clients:
            await c.send(t.TrayHello())
            await c.recv()
        extra = Client(*await asyncio.open_unix_connection(str(a.tray.path)))
        assert await asyncio.wait_for(extra.r.read(), 5) == b""          # abgewiesen
        assert len(a.tray.clients) == trayserver.MAX_CLIENTS_PER_USER
        await a.tray.stop()
    asyncio.run(scenario())


def test_stuck_clients_block_tick_only_once(monkeypatch):
    """Mehrere Clients, die nie lesen, halten den Takt zusammen höchstens ein Zeitlimit lang auf."""
    import time as clock

    from kidctl_agent import trayserver
    monkeypatch.setattr(trayserver, "SEND_TIMEOUT", 0.2)

    async def scenario():
        a, _ = make_agent()
        a.tray.clients |= {trayserver._Client(ME, _StuckWriter()) for _i in range(5)}
        start = clock.monotonic()
        await a.tray.push_states(0.0)
        assert clock.monotonic() - start < 0.5 and not a.tray.clients
    asyncio.run(scenario())


def test_pipe_accept_survives_create_error(monkeypatch):
    from kidctl_agent.win import pipeserver as ps
    calls = []

    def create(*_a, **_k):
        calls.append(1)
        if len(calls) < 3:
            raise OSError("knapp")
        return 7
    monkeypatch.setattr(ps.api, "create_pipe", create)
    monkeypatch.setattr(ps, "RETRY_SECONDS", 0)
    srv = ps.PipeTrayServer(None, None)
    srv._sa = None
    assert srv._next_pipe() == 7
