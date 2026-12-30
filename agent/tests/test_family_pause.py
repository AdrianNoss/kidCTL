"""Familienpause mit erlaubten Programmen: Entscheidung, Vorwarnung, Programmkontrolle (Linux/Windows), Zeitzählung."""

import asyncio
import signal
from datetime import timedelta, timezone
from types import SimpleNamespace

import pytest

from kidctl_agent import accounting, store
from kidctl_agent.pause import FamilyPause
from kidctl_agent.rules import LOCKED, QUOTA, Decision
from kidctl_agent.win import watcher as winwatcher
from kidctl_common import protocol as p
from test_enforcer import Clock, FakeNotifier, sess
from test_free_apps import FIREFOX, GCOMPRIS, WRITER, _agent
from test_programs import FakeAgent, make_watcher, proc
from test_windows_programs import FakeAgent as WinFakeAgent
from test_windows_programs import FakeProcs
from test_windows_programs import proc as winproc

PAUSED = Decision(True, 3600, pause=True)
FREE = Decision(True, 3600)


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "STATE_DIR", tmp_path)


def _paused_agent(monkeypatch, tmp_path, free=(GCOMPRIS,), ready=True, **child):
    a, me = _agent(monkeypatch, tmp_path, list(free), {})
    c = a.policy.children[0].model_copy(update={"locked": True, "lock_free_apps": True, **child})
    a.policy = a.policy.model_copy(update={"children": [c]})
    a.programs.base_exact = frozenset({"/usr/bin/kwin_wayland"}) if ready else frozenset()
    return a, me


# ---------- Entscheidung ----------

def _noon(a):
    return a.now_local().replace(hour=12, minute=0)


def test_pause_keeps_session_only_with_allowed_programs(monkeypatch, tmp_path):
    a, me = _paused_agent(monkeypatch, tmp_path)
    d = a.decisions(_noon(a))[me]
    assert d.allowed and d.pause and d.remaining_seconds == 3600


@pytest.mark.parametrize("kw", [{"free": ()}, {"free": (FIREFOX,)}, {"ready": False}, {"lock_free_apps": False},
                                {"program_mode": "enforce", "allowed_programs": [WRITER]}])
def test_full_lock_when_nothing_allowed_or_not_enforceable(monkeypatch, tmp_path, kw):
    a, me = _paused_agent(monkeypatch, tmp_path, **kw)
    d = a.decisions(_noon(a))[me]
    assert not d.allowed and d.reason == LOCKED and not d.pause


def test_time_rules_still_apply_and_pause_expires_offline(monkeypatch, tmp_path):
    a, me = _paused_agent(monkeypatch, tmp_path)
    now = _noon(a)
    a.usage.local[(me, now.date().isoformat())] = 3600.0
    d = a.decisions(now)[me]
    assert not d.allowed and d.reason == QUOTA and d.pause
    until = now.astimezone(timezone.utc) + timedelta(minutes=30)
    a, me = _paused_agent(monkeypatch, tmp_path, locked_until=until)
    a.usage.local.clear()
    assert a.decisions(now + timedelta(minutes=29))[me].pause
    after = a.decisions(now + timedelta(minutes=30))[me]
    assert after.allowed and not after.pause


def test_pause_keys_in_enforce_mode_need_release(monkeypatch, tmp_path):
    a, me = _paused_agent(monkeypatch, tmp_path, free=(GCOMPRIS, WRITER), program_mode="enforce",
                          allowed_programs=[GCOMPRIS, FIREFOX])
    assert a.pause_keys(me, a.now_local().date()) == {GCOMPRIS}


def test_old_agent_reads_full_lock():
    raw = p.ChildPolicy(id=1, name="x", rules=[], locked=True, lock_free_apps=True).model_dump()
    assert raw["locked"] is True          # ohne Kenntnis von lock_free_apps: gesperrt


# ---------- Vorwarnung ----------

def _pause():
    nt, clk = FakeNotifier(), Clock()
    return FamilyPause(nt, clk), nt, clk


def _step(fp, d, sessions=None, grace=60):
    return asyncio.run(fp.step([sess("1")] if sessions is None else sessions, {"max": d}, {"max": grace}))


def test_warning_then_active_then_end():
    fp, nt, clk = _pause()
    assert not _step(fp, FREE)
    assert not _step(fp, PAUSED) and not fp.active
    assert "In 1 min" in nt.sent[0][2]
    clk.t += 59
    assert not _step(fp, PAUSED)
    clk.t += 1
    assert _step(fp, PAUSED) and fp.active == {"max"}
    assert not _step(fp, PAUSED) and len(nt.sent) == 1
    assert _step(fp, FREE) and not fp.active
    assert nt.sent[-1][1] == "Familienpause beendet"


def test_long_grace_reminds_once_and_zero_grace_is_immediate():
    fp, nt, clk = _pause()
    _step(fp, PAUSED, grace=600)
    clk.t += 550
    _step(fp, PAUSED, grace=600)
    _step(fp, PAUSED, grace=600)
    assert [b[2].split(" werden")[0] for b in nt.sent] == ["In 10 min", "In 1 min"]
    fp, nt, _ = _pause()
    assert _step(fp, PAUSED, grace=0) and fp.active == {"max"}


def test_login_during_pause_has_no_grace():
    fp, nt, _ = _pause()
    assert _step(fp, PAUSED, sessions=[]) and fp.active == {"max"} and not nt.sent
    _step(fp, PAUSED)
    assert nt.sent[0][2] == "Nur erlaubte Programme laufen."


def test_time_up_during_pause_keeps_programs_closed():
    fp, _, _ = _pause()
    _step(fp, PAUSED, grace=0)
    assert not _step(fp, Decision(False, 0, QUOTA, pause=True)) and fp.active == {"max"}


def test_cancelled_during_warning():
    fp, nt, clk = _pause()
    _step(fp, PAUSED)
    assert not _step(fp, FREE) and not fp.deadline
    clk.t += 120
    assert not _step(fp, FREE)


# ---------- Programmkontrolle ----------

def test_linux_watcher_closes_everything_else():
    agent = FakeAgent("off")      # auch ohne Programmkontrolle
    procs = {1: proc("/usr/bin/kwin_wayland", pid=1, uid=agent.uid), 2: proc("/usr/bin/gcompris-qt", pid=2, uid=agent.uid),
             3: proc("/usr/lib/firefox/firefox", pid=3, uid=agent.uid)}
    w, killed, _ = make_watcher(agent, procs)
    asyncio.run(w.scan())
    assert killed == []
    agent.pause_users, agent.pause_keys = {agent.user}, lambda user, day: {GCOMPRIS}
    asyncio.run(w.apply_pause())
    assert killed == [(3, signal.SIGKILL)] and agent.desktop.sent == []   # Beginn: Vorwarnung kam schon
    procs[4] = proc("/usr/lib/firefox/firefox", pid=4, uid=agent.uid)
    asyncio.run(w.scan())
    assert killed[1:] == [(3, signal.SIGKILL)] * (len(killed) - 2) + [(4, signal.SIGKILL)]
    assert agent.desktop.sent[0][1] == "Familienpause"
    assert not w.recent_items(agent.user) and not w.pending     # kein Sperrprotokoll, keine Freigabe-Anfrage
    assert w.targets() == {} and w.users() == set()             # kein noexec-Mount wegen der Pause


def test_windows_watcher_closes_everything_else(state):
    async def main():
        agent = WinFakeAgent(mode="off")
        spiel, lern = r"C:\Program Files\Spiel\spiel.exe", r"C:\Program Files\Lern\lern.exe"
        fp = FakeProcs({10: winproc(spiel, pid=10), 11: winproc(lern, pid=11),
                        12: winproc(spiel, pid=12, sid="S-1-5-21-1-2-3-1001")})
        cat = winwatcher.catalog_mod.Catalog(apps=[p.AppEntry(key="exe:" + spiel, name="Spiel"),
                                                   p.AppEntry(key="exe:" + lern, name="Lern")],
                                             pfns=set(), known_pfns=set())
        w = winwatcher.WinProgramWatcher(agent, procs=fp, scan_catalog=lambda *a, **k: cat)
        await w.refresh_catalog()
        await w.scan()
        assert fp.killed == []
        agent.pause_users, agent.pause_keys = {"kind"}, lambda user, day: {"exe:" + lern}
        await w.apply_pause()
        assert fp.killed == [10] and agent.notified == []
        fp.table[14] = winproc(spiel, pid=14)
        await w.scan()
        assert fp.killed == [10, 14]
        assert agent.notified[0][1] == "Familienpause" and w.targets() == {}
    asyncio.run(main())


# ---------- Takt ----------

def test_time_stands_still_during_pause(monkeypatch, tmp_path):
    a, me = _paused_agent(monkeypatch, tmp_path, lock_grace_seconds=60,
                          rules=[p.DayRule(weekday=d, quota_minutes=600, window_start="00:00", window_end="23:59:59")
                                 for d in range(7)])
    clk = Clock()
    monkeypatch.setattr(accounting, "boottime", clk)
    nt = FakeNotifier()
    a.pause = FamilyPause(nt, clk)
    a.desktop = a.enforcer.desktop = nt
    session = SimpleNamespace(**{**sess("1", user=me).__dict__, "is_user_session": True, "counts": True, "graphical": False})
    sessions = [session]

    async def _sessions():
        return sessions

    async def _nothing(*_a, **_k):
        pass
    a.logind = SimpleNamespace(sessions=_sessions)
    locked = []
    a.loginlock = SimpleNamespace(update=locked.append)
    a.tray = SimpleNamespace(push_states=_nothing)
    a._maintain = a._enforce_more = a._day_changed = _nothing
    a._collect_blocked_domains = lambda: None
    scans = []

    async def scan():
        scans.append(set(a.pause_users))
    a.programs.scan = scan
    a._synced = True
    day = a.now_local().date().isoformat()

    def tick():
        clk.t += 5
        asyncio.run(a.tick_once())
    tick()
    for _ in range(12):
        tick()
    assert a.pause_users == {me} and scans == [{me}] and locked[-1] == set()
    used = a.usage.local[(me, day)]
    assert used == 60.0                       # die Vorwarnung zählt noch
    for _ in range(5):
        tick()
    assert a.usage.local[(me, day)] == used
    st = a.tray_state(me)
    assert st.family_pause and st.free and st.family_pause_until is None
