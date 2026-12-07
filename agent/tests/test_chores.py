"""Aufgaben (K6): Liste in der Tray-App, Meldung über die Warteschlange, Zählung, Benachrichtigungen."""

import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from kidctl_common import protocol as p
from kidctl_common import tray as t

from kidctl_agent import store
from test_tray import ME, chat_msg, connect, make_agent, policy


def _today():
    """„Heute“ wie der Agent: in der Zeitzone der Policy, nicht des Testrechners (CI läuft in UTC)."""
    return datetime.now(ZoneInfo(policy().timezone)).date()


def _with_chores(left=None, used=0, day=None):
    pol = policy()
    child = pol.children[0]
    child.chores = [p.ChoreDef(id=3, name="Zimmer aufräumen", minutes=15, per_day=1, used=used),
                    p.ChoreDef(id=4, name="Auto waschen", minutes=30, games=True, per_day=0)]
    child.chore_day, child.chore_left_minutes = day or _today(), left
    store.save(store.POLICY_FILE, pol.model_dump(mode="json"))


def test_state_lists_chores_and_report_queues():
    async def scenario():
        _with_chores(left=20)
        a, _ = make_agent(connected=True)
        _with_chores(left=20)
        a.policy = p.Policy.model_validate(store.load(store.POLICY_FILE))
        st = a.tray_state(ME)
        assert [(c.id, c.minutes, c.once, c.available) for c in st.chores] == [(3, 15, False, True), (4, 30, True, True)]
        assert st.chores_left_minutes == 20
        c = await connect(a)
        await c.send(t.TrayHello())
        await c.recv()
        await c.recv()
        await c.send(t.TrayChoreDone(chore_id=3, note="auch den Flur"))
        queued = await c.recv(skip_state=True)
        assert isinstance(queued, t.TrayQueued) and queued.kind == "chore_done"
        sent = [m for m in a.conn.sent if isinstance(m, p.ChoreDone)]
        assert [(m.chore_id, m.note, m.username) for m in sent] == [(3, "auch den Flur", ME)]
        assert not next(ch for ch in a.tray_state(ME).chores if ch.id == 3).available   # Warteschlange zählt
        await c.send(t.TrayChoreDone(chore_id=3))
        assert "Schon gemeldet" in (await c.recv(skip_state=True)).message
        await c.send(t.TrayChoreDone(chore_id=99))
        assert "gibt es nicht mehr" in (await c.recv(skip_state=True)).message
        assert len([m for m in a.conn.sent if isinstance(m, p.ChoreDone)]) == 1
        await a.tray.stop()
    asyncio.run(scenario())


def test_count_from_policy_resets_on_new_day():
    a, _ = make_agent()
    _with_chores(used=1)
    a.policy = p.Policy.model_validate(store.load(store.POLICY_FILE))
    assert not a.tray_state(ME).chores[0].available
    _with_chores(used=1, day=_today() - timedelta(days=1), left=10)   # Zählung von gestern
    a.policy = p.Policy.model_validate(store.load(store.POLICY_FILE))
    st = a.tray_state(ME)
    assert st.chores[0].available and st.chores_left_minutes is None


def test_decisions_notify_child():
    async def scenario():
        a, desk = make_agent()
        a._sessions = await a.logind.sessions()
        base = dict(from_child=True, kind="chore_done", chore_name="Zimmer aufräumen", requested_minutes=15)
        await a.on_chat_message(chat_msg(1))                                   # erster Abgleich
        await a.on_chat_message(chat_msg(8, status="pending", **base))
        await a.on_chat_message(chat_msg(8, status="approved", approved_minutes=15, credit_day=date.today(), **base))
        await a.on_chat_message(chat_msg(9, status="pending", **base))
        await a.on_chat_message(chat_msg(9, status="approved", approved_minutes=10,
                                         credit_day=date.today() + timedelta(days=1), **base))
        await a.on_chat_message(chat_msg(10, status="pending", **base))
        await a.on_chat_message(chat_msg(10, status="rejected", **base))
        await a.on_chat_message(chat_msg(11, status="pending", **base))
        await a.on_chat_message(chat_msg(11, status="expired", **base))
        assert desk.sent[-4:] == [
            (ME, "Aufgabe bestätigt", "„Zimmer aufräumen“: +15 Minuten"),
            (ME, "Aufgabe bestätigt", "„Zimmer aufräumen“: +10 Minuten für morgen"),
            (ME, "Aufgabe nicht anerkannt", "Deine Eltern haben „Zimmer aufräumen“ nicht bestätigt."),
            (ME, "Aufgabe nicht bestätigt", "„Zimmer aufräumen“ wurde nicht rechtzeitig bestätigt.")]
    asyncio.run(scenario())
