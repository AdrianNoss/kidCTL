"""Vertrauensmodus (K13): Einstellung, Policy-Felder, Push an die Eltern beim Überschreiten und bei +60 min."""

import json
from datetime import time

from sqlalchemy import select

from kidctl_common import protocol as p

from app import i18n, trust
from app.models import Child, ChildAppRule, TrustNotice, UsageRecord, WeekdayRule
from app.schedule import today_local
from conftest import SessionLocal
from test_chat import connected
from test_chores import _policy


def _pushes(monkeypatch) -> list[tuple[str, str, str]]:
    sent = []

    def fake(title, body, url="/", tag=None, *, family_id):
        with i18n.use("de"):
            sent.append((title(), body(), url))
    monkeypatch.setattr(trust.push, "notify_parents", fake)
    return sent


def _usage(child_id, seconds, games=0, limits=None):
    with SessionLocal() as db:
        rec = db.scalar(select(UsageRecord).where(UsageRecord.child_id == child_id))
        if rec is None:
            rec = UsageRecord(device_id=None, username="max", day=today_local(), child_id=child_id)
            db.add(rec)
        rec.seconds, rec.game_seconds = seconds, games
        rec.limit_seconds = json.dumps(limits) if limits else None
        db.commit()
        return trust.check(db, {(child_id, today_local())})


def test_settings_policy_and_old_devices(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        page = client.get(f"/children/{child_id}/zeiten").text
        assert 'id="vertrauen"' in page and "Vertrauensmodus verwenden" in page
        r = client.post(f"/children/{child_id}/trust", data={"csrf_token": tok, "trust_mode": "1", "cap": "30"},
                        follow_redirects=False)
        assert r.status_code == 303
        pol = _policy(ws, child_id)
        assert pol.trust_mode is True and pol.trust_cap_minutes == 30
        assert "kennt den Vertrauensmodus noch nicht" in client.get(f"/children/{child_id}/zeiten").text
        assert client.post(f"/children/{child_id}/trust", data={"csrf_token": tok, "trust_mode": "1", "cap": "x"}
                           ).status_code == 400
        client.post(f"/children/{child_id}/trust", data={"csrf_token": tok, "cap": ""})
        with SessionLocal() as db:
            c = db.get(Child, child_id)
            assert (c.trust_mode, c.trust_cap_minutes) == (False, None)
        assert _policy(ws, child_id).trust_mode is False


def test_push_levels_once_per_limit(client, parent, monkeypatch):
    sent = _pushes(monkeypatch)
    with connected(client, parent) as (ws, child_id, tok):
        with SessionLocal() as db:
            for r in db.scalars(select(WeekdayRule).where(WeekdayRule.child_id == child_id)):
                r.quota_minutes, r.game_minutes = 60, 30
                r.window_start, r.window_end = time(0, 0), time(23, 59)
            db.add(ChildAppRule(child_id=child_id, key="cat:browser", limit_minutes=20))
            db.commit()
        assert _usage(child_id, 3700) == 0                    # Vertrauensmodus aus: kein Push
        client.post(f"/children/{child_id}/trust", data={"csrf_token": tok, "trust_mode": "1"})
        assert _usage(child_id, 3500) == 0                    # noch unter der Zeit
        assert _usage(child_id, 3700) == 1
        assert sent[-1][0] == "Max ist über dem Limit" and "Bildschirmzeit" in sent[-1][1]
        assert sent[-1][2] == f"/children/{child_id}"
        assert _usage(child_id, 5000) == 0                    # gleiche Stufe: nichts Neues
        assert _usage(child_id, 3600 + 3600 + 10) == 1        # +60 min
        assert sent[-1][0] == "Max ist seit 1 Stunde über dem Limit"
        assert _usage(child_id, 9000) == 0                    # höchstens zweimal je Grenze
        # Spiele und Programm-Limit getrennt
        assert _usage(child_id, 9000, games=1900, limits={"cat:browser": 1300}) == 2
        assert {"die Spielzeit" in b for _t, b, _u in sent[-2:]} == {True, False}
        assert any("Browser" in b for _t, b, _u in sent[-2:])
        with SessionLocal() as db:
            assert {(n.key, n.level) for n in db.scalars(select(TrustNotice))} == {
                ("screen", 2), ("games", 1), ("cat:browser", 1)}
        page = client.get(f"/children/{child_id}").text
        assert "Vertrauensmodus: +90 min über der Zeit" in page


def test_policy_default_off():
    assert p.ChildPolicy(id=1, name="x", rules=[]).trust_mode is False
