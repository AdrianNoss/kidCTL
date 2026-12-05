"""Nintendo Switch (Phase 2): Switch-Anteil aus ``UsageUpdate`` – zählt über ``others_seconds`` mit, Tray zeigt ihn."""

import asyncio

from kidctl_common import protocol as p

from kidctl_agent.accounting import Usage
from test_tray import ME, make_agent


def test_usage_update_switch_seconds_in_tray_and_persisted():
    async def scenario():
        a, _desk = make_agent()
        a._sessions = await a.logind.sessions()
        today = a.now_local().date()
        before = a.tray_state(ME).used_seconds
        await a.on_message(p.UsageUpdate(child_id=1, day=today, others_seconds=1800, others_game_seconds=1800,
                                         switch_seconds=1200))
        st = a.tray_state(ME)
        assert st.switch_seconds == 1200 and st.used_seconds == before + 1800
        assert st.game_used_seconds >= 1800
        u = Usage._parse({"switch": {f"1|{today.isoformat()}": 1200}})
        assert u.switch_seconds(1, today) == 1200
        a.usage.prune(today)
        assert a.usage.switch_seconds(1, today) == 1200
        await a.on_message(p.UsageUpdate(child_id=1, day=today, others_seconds=0))   # älterer Server: kein Feld
        assert a.tray_state(ME).switch_seconds == 0
    asyncio.run(scenario())
