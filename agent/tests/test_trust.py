"""Vertrauensmodus (K13): Regeln, Hinweise an das Kind, keine Abmeldung, Notbremse, Tray-Zustand."""

import asyncio
from datetime import date, datetime, time

from kidctl_common.protocol import AppLimit, ChildPolicy, DayRule

from kidctl_agent.rules import QUOTA, WINDOW_CLOSED, evaluate, hard_seconds
from kidctl_agent.trust import REMIND_EVERY, AppTexts, GameTexts, ScreenTexts, TrustNotifier
from test_enforcer import make, sess
from test_tray import ME, make_agent

TUE = date(2026, 10, 13)


def child(trust=True, cap=None, games=None):
    return ChildPolicy(id=1, name="Max", trust_mode=trust, trust_cap_minutes=cap, rules=[
        DayRule(weekday=d, quota_minutes=60, window_start=time(8), window_end=time(20), game_minutes=games)
        for d in range(7)])


def at(h, m=0):
    return datetime.combine(TUE, time(h, m))


def run(coro):
    return asyncio.run(coro)


def test_rules_soft_quota_hard_window_and_cap():
    d = evaluate(child(), at(12), 600)                      # vor dem Ende: hart erst am Fensterende
    assert d.allowed and d.soft_seconds == 3000 and d.remaining_seconds == 8 * 3600
    d = evaluate(child(), at(12), 5400)                     # 30 min über der Zeit: weiter erlaubt
    assert d.allowed and d.soft_seconds == -1800
    assert evaluate(child(), at(20, 30), 0).reason == WINDOW_CLOSED   # Zeitfenster bleibt hart
    d = evaluate(child(cap=30), at(12), 4500)               # Notbremse +30 min: noch 15 min
    assert d.allowed and d.remaining_seconds == 900 and d.soft_seconds == -900
    assert evaluate(child(cap=30), at(12), 5400).reason == QUOTA
    d = evaluate(child(trust=False), at(12), 600)
    assert d.soft_seconds is None and d.remaining_seconds == 3000
    assert hard_seconds(child(), -100) is None and hard_seconds(child(cap=10), -100) == 500
    assert hard_seconds(child(trust=False), -100) == -100 and hard_seconds(None, 5) == 5


def test_notifier_warns_once_then_reminds():
    _e, _lg, nt, _clk = make()
    n = TrustNotifier(nt)

    async def steps(*values, active=True, texts=ScreenTexts()):
        for v in values:
            await n.step(ME, 1001, TUE, "screen", v, active, texts)

    run(steps(16 * 60, 15 * 60, 14 * 60, 5 * 60, 60))
    assert [s[2].startswith("Noch") and "Eltern werden informiert" in s[2] for s in nt.sent] == [True] * 3
    run(steps(0, -60, -REMIND_EVERY + 1))
    assert nt.sent[-1][1] == "Bildschirmzeit aufgebraucht" and len(nt.sent) == 4
    run(steps(-REMIND_EVERY, -REMIND_EVERY - 30, -2 * REMIND_EVERY))
    assert [s[2] for s in nt.sent[4:]] == ["Du bist seit 15 Minuten über deiner Bildschirmzeit.",
                                         "Du bist seit 30 Minuten über deiner Bildschirmzeit."]
    run(steps(10 * 60, 0))                                   # Gutschrift: wieder scharf
    assert nt.sent[-1][1] == "Bildschirmzeit aufgebraucht"
    before = len(nt.sent)
    run(steps(-60, active=False, texts=GameTexts()))         # Spiel läuft nicht: still
    assert len(nt.sent) == before
    run(n.step(ME, 1001, TUE, "cat:browser", -60, True, AppTexts(lambda: "Browser")))
    assert nt.sent[-1][1:3] == ("Zeit für Browser aufgebraucht", "Deine Eltern werden informiert. Browser bleibt offen.")


def test_enforcer_no_logout_in_trust_mode():
    e, _lg, nt, clk = make()
    d = evaluate(child(), at(12), 5400)
    for _ in range(3):
        run(e.step(TUE, [sess("1")], {"max": d}))
        clk.t += 200
    assert not nt.logouts and "max" not in e.deadline
    assert [s[1] for s in nt.sent] == ["Bildschirmzeit aufgebraucht"]
    run(e.step(TUE, [sess("1")], {"max": evaluate(child(cap=30), at(12), 5400)}))   # Notbremse erreicht
    assert "max" in e.deadline and nt.sent[-1][1] == "Bildschirmzeit zu Ende"


def test_tray_state_and_game_hard():
    a, _desk = make_agent()
    c = a.policy.children[0]
    c.trust_mode = True
    for r in c.rules:
        r.game_minutes = 30
    c.app_limits = [AppLimit(key="cat:browser", minutes=10)]
    a.usage.used_seconds = lambda *args: 3600 + 25 * 60
    a.usage.used_game_seconds = lambda *args: 40 * 60
    a.usage.used_limit_seconds = lambda *args: 0
    st = a.tray_state(ME)
    assert st.trust and st.allowed and st.remaining_seconds == 0 and st.over_seconds == 25 * 60
    assert st.game_over_seconds == 10 * 60
    today = a.now_local().date()
    assert a.game_hard(ME, today) is None                   # ohne Notbremse: Spiele bleiben offen
    c.trust_cap_minutes = 15
    assert a.game_hard(ME, today) == 5 * 60
    assert a.limit_hard(ME, today, c.app_limits[0]) == 25 * 60
    c.trust_mode = False
    assert a.game_hard(ME, today) == -10 * 60 and not a.tray_state(ME).trust
