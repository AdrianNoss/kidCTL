"""Nintendo Phase 2 (spec.md „Nintendo Phase 2“): Switch-Zeit im Kontingent, Sollwert, Schreiben nur bei Änderung,
Sichern/Wiederherstellen, geteilte Konsolen, Schreibfehler. Ohne echte Nintendo-Aufrufe (``_write`` ist eine Attrappe).
"""

import json
from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pytest
from pynintendoauth.exceptions import InvalidSessionTokenException
from pynintendoparental.exceptions import ExtraPlayingTimeActiveError
from sqlalchemy import select

from kidctl_common import protocol as p

from app import nintendo, policy, trust
from app import schedule as sch
from app.models import Child, DayException, NintendoConsole, NintendoLink, NintendoPlayer, WeekdayRule
from conftest import TEST_FAMILY, SessionLocal
from test_nintendo import _child, _device, _fake_fetch, _linked, _run

ALL_DAY = (time(0), time(23, 59, 59))


def _pcs(timer="EACH_DAY_OF_THE_WEEK", restriction="ALARM", limit=120):
    ttp = {"enabled": limit is not None, "limitTime": limit}
    return {"playTimerRegulations": {"timerMode": timer, "restrictionMode": restriction,
                                     "dailyRegulations": {"timeToPlayInOneDay": ttp}}}


def _rules(cid, quota=120, games=None, window=ALL_DAY, blocks=None):
    with SessionLocal() as db:
        child = db.get(Child, cid)
        have = {r.weekday: r for r in child.rules}
        for d in range(7):
            r = have.get(d) or WeekdayRule(child_id=cid, weekday=d)
            r.quota_minutes, r.window_start, r.window_end, r.game_minutes = quota, window[0], window[1], games
            r.block_list = blocks or []
            db.add(r)
        child.vacation_rules = []
        db.commit()


def _assign(key, cid):
    with SessionLocal() as db:
        pid = db.scalar(select(NintendoPlayer.id).where(NintendoPlayer.player_key == key))
        nintendo.assign(db, pid, cid)
        db.commit()


def _console():
    with SessionLocal() as db:
        con = db.scalar(select(NintendoConsole))
        db.expunge(con)
        return con


@pytest.fixture
def writes(monkeypatch):
    """``_write`` ersetzen: sammelt (device_id, Schritte); ``fail`` = nächste Ausnahme."""
    rec = SimpleNamespace(calls=[], fail=None)

    async def write(dev, ops):
        if rec.fail is not None:
            e, rec.fail = rec.fail, None
            raise e
        rec.calls.append((dev.device_id, list(ops)))
    monkeypatch.setattr(nintendo, "_write", write)
    return rec


def _setup(client, parent, monkeypatch, pcs=None, quota=120, games=None):
    """Kind Max mit Profil p1 (40 min heute), Konsole einmal abgerufen."""
    cid, tok = _child(client, parent)
    _rules(cid, quota, games)
    _linked()
    _fake_fetch(monkeypatch, ([_device(pcs=pcs or _pcs())], set()))
    _run(nintendo.poll_family(TEST_FAMILY, None))
    _assign("p1", cid)
    return cid, tok


def _poll(monkeypatch, **kw):
    _fake_fetch(monkeypatch, ([_device(**kw)], set()))
    return _run(nintendo.poll_family(TEST_FAMILY, None))


# ---------- Abbildung und reine Rechnung ----------

def test_snapshot_reads_play_timer_settings():
    c = nintendo.snapshot(_device(pcs=_pcs("DAILY", "FORCED_TERMINATION", 90), extra=15))
    assert (c.timer_mode, c.restriction_mode, c.daily_limit, c.extra_active) == ("DAILY", "FORCED_TERMINATION", 90, True)
    c = nintendo.snapshot(_device(pcs=_pcs(limit=None)))
    assert c.daily_limit is None and not c.extra_active
    assert nintendo.snapshot(_device()).timer_mode == ""            # ohne Einstellungen: unbekannt, nicht steuerbar


def test_target_and_ops_only_for_differences():
    con = SimpleNamespace(used_minutes=45, timer_mode="DAILY", daily_limit=125, restriction_mode="FORCED_TERMINATION")
    child = SimpleNamespace(trust_mode=False)
    want = nintendo.target(con, child, 80)
    assert want == {"timer_mode": "DAILY", "daily_limit": 125, "restriction_mode": "FORCED_TERMINATION"}
    assert nintendo.steer_ops(con, want) == []                       # alles schon so → nichts schreiben
    assert nintendo.steer_ops(con, nintendo.target(con, child, 0)) == [("daily_limit", 45)]   # gesperrt
    assert nintendo.target(con, child, 400)["daily_limit"] is None   # über 360 min → kein Limit
    assert nintendo.target(con, child, None)["daily_limit"] is None  # Familie pausiert
    assert nintendo.target(con, SimpleNamespace(trust_mode=True), 10)["restriction_mode"] == "ALARM"
    con.timer_mode = "EACH_DAY_OF_THE_WEEK"
    assert [k for k, _v in nintendo.steer_ops(con, nintendo.target(con, child, 0))] == ["timer_mode", "daily_limit"]


def test_restore_ops_order():
    backup = json.dumps({"timer_mode": "EACH_DAY_OF_THE_WEEK", "daily_limit": 120, "restriction_mode": "ALARM"})
    con = SimpleNamespace(backup=backup, timer_mode="DAILY", daily_limit=45, restriction_mode="FORCED_TERMINATION")
    assert nintendo.restore_ops(con) == [("daily_limit", 120), ("timer_mode", "EACH_DAY_OF_THE_WEEK"),
                                         ("restriction_mode", "ALARM")]
    # Konsole steht inzwischen auf „pro Wochentag“: Limit „täglich“ geht nur im Modus „täglich“
    con = SimpleNamespace(backup=json.dumps({"timer_mode": "DAILY", "daily_limit": None,
                                             "restriction_mode": "FORCED_TERMINATION"}),
                          timer_mode="EACH_DAY_OF_THE_WEEK", daily_limit=45, restriction_mode="FORCED_TERMINATION")
    assert nintendo.restore_ops(con) == [("timer_mode", "DAILY"), ("daily_limit", None)]


# ---------- Zählen ----------

def test_switch_time_counts_towards_quota_games_and_updates(client, parent, monkeypatch):
    cid, _tok = _setup(client, parent, monkeypatch, games=60)
    today = sch.today_local()
    with SessionLocal() as db:
        child = db.get(Child, cid)
        assert nintendo.switch_seconds(db, cid, today) == 40 * 60
        st = policy.day_status(db, child)
        assert st.used_seconds == 40 * 60 and st.switch_seconds == 40 * 60 and st.remaining_minutes == 80
        assert policy.day_status(db, child, switch=False).used_seconds == 0      # Bildschirmzeit-Statistik nur PC
        upd = policy.usage_update(db, 999, cid, today)
        assert (upd.others_seconds, upd.others_game_seconds, upd.switch_seconds) == (2400, 2400, 2400)
        assert dict(trust.overruns(db, child, today))["games"] == (40 - 60) * 60
        assert nintendo.rest_minutes(db, child) == 20                            # Spiele-Limit 60 − 40
    heute = client.get(f"/children/{cid}").text
    assert "davon Nintendo Switch: 0:40 h" in heute
    assert "Bildschirmzeit" in client.get(f"/children/{cid}/stats").text


def test_rest_zero_when_locked_outside_window_or_blocked(client, parent, monkeypatch):
    cid, _tok = _setup(client, parent, monkeypatch)
    today = sch.today_local()
    _rules(cid, window=(time(8), time(20)), blocks=[p.Block(start=time(10), end=time(11), name="Schule")])
    with SessionLocal() as db:
        child = db.get(Child, cid)
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(9))) == 80
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(10, 30))) == 0     # Sperrzeit
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(21))) == 0        # Fenster zu
        db.add(DayException(child_id=cid, day=today, extra_minutes=30, extra_game_minutes=0))  # Gutschrift
        db.flush()
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(9))) == 110
        child.locked = True
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(9))) == 0
    _rules(cid, window=(time(18), time(2)))                                      # Fenster über Mitternacht
    with SessionLocal() as db:
        child = db.get(Child, cid)
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(1))) == 80
        assert nintendo.rest_minutes(db, child, datetime.combine(today, time(3))) == 0


def test_protocol_field_and_version():
    assert p.PROTOCOL_VERSION == 3 and {2, 3} <= p.SUPPORTED_VERSIONS
    old = p.UsageUpdate.model_validate({"type": "usage_update", "child_id": 1, "day": "2026-12-05",
                                        "others_seconds": 60})
    assert old.switch_seconds == 0


# ---------- Steuern ----------

def test_control_writes_only_on_change_and_follows_lock(client, parent, monkeypatch, writes):
    cid, tok = _setup(client, parent, monkeypatch)
    _poll(monkeypatch, pcs=_pcs())
    assert writes.calls == []                                                    # Schalter aus → nichts
    with SessionLocal() as db:
        con_id = db.scalar(select(NintendoConsole.id))
    page = client.get("/settings").text
    assert "Spielzeit von KidCTL steuern" in page and "Max" in page
    client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": con_id, "on": "1"})
    con = _console()
    assert con.control and json.loads(con.backup) == {"timer_mode": "EACH_DAY_OF_THE_WEEK", "daily_limit": 120,
                                                      "restriction_mode": "ALARM"}
    with SessionLocal() as db:
        assert db.scalar(select(NintendoLink)).next_poll_at <= nintendo.utcnow()   # gleich abrufen

    _poll(monkeypatch, pcs=_pcs())
    assert writes.calls == [("dev1", [("timer_mode", "DAILY"), ("daily_limit", 45 + 80),
                                      ("restriction_mode", "FORCED_TERMINATION")])]
    _poll(monkeypatch, pcs=_pcs("DAILY", "FORCED_TERMINATION", 125))
    assert len(writes.calls) == 1                                                # Konsole meldet Sollwert

    with SessionLocal() as db:
        db.get(Child, cid).locked = True
        db.commit()
    _poll(monkeypatch, pcs=_pcs("DAILY", "FORCED_TERMINATION", 125))
    assert writes.calls[-1] == ("dev1", [("daily_limit", 45)])                  # gesperrt → Limit = bisher gespielt
    with SessionLocal() as db:
        child = db.get(Child, cid)
        child.locked, child.trust_mode = False, True
        db.commit()
    _poll(monkeypatch, pcs=_pcs("DAILY", "FORCED_TERMINATION", 45))
    assert writes.calls[-1] == ("dev1", [("daily_limit", 125), ("restriction_mode", "ALARM")])   # weicher Modus


def test_write_errors_shown_and_auth_error_reauth(client, parent, monkeypatch, writes):
    cid, tok = _setup(client, parent, monkeypatch)
    with SessionLocal() as db:
        nintendo.enable_control(db, db.scalar(select(NintendoConsole.id)))
        db.commit()
    _poll(monkeypatch, pcs=_pcs(), extra=30)                                     # Bonuszeit aus der Nintendo-App
    assert writes.calls == [] and _console().write_error == "extra_time"
    devices = client.get("/devices").text
    assert "Schreibfehler" in devices and "Bonuszeit" in devices
    assert "Bonuszeit" in client.get("/settings").text

    writes.fail = ExtraPlayingTimeActiveError(30)
    _poll(monkeypatch, pcs=_pcs())
    assert _console().write_error == "extra_time"
    writes.fail = OSError("weg")
    _poll(monkeypatch, pcs=_pcs())
    assert _console().write_error == "network"
    _poll(monkeypatch, pcs=_pcs())
    assert _console().write_error == "" and len(writes.calls) == 1               # nächster Abruf klappt

    writes.fail = InvalidSessionTokenException(400, "invalid_grant")
    _poll(monkeypatch, pcs=_pcs())
    with SessionLocal() as db:
        row = db.scalar(select(NintendoLink))
        assert row.status == nintendo.REAUTH and row.next_poll_at is None        # kein Retry


def test_disable_restores_backup(client, parent, monkeypatch, writes):
    cid, tok = _setup(client, parent, monkeypatch)
    con_id = _console().id
    client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": con_id, "on": "1"})
    _poll(monkeypatch, pcs=_pcs())
    client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": con_id})   # aus
    assert not _console().control and _console().backup
    assert "werden auf der Switch wiederhergestellt" in client.get("/settings").text
    _poll(monkeypatch, pcs=_pcs("DAILY", "FORCED_TERMINATION", 125))
    assert writes.calls[-1] == ("dev1", [("daily_limit", 120), ("timer_mode", "EACH_DAY_OF_THE_WEEK"),
                                         ("restriction_mode", "ALARM")])
    assert _console().backup is None
    n = len(writes.calls)
    _poll(monkeypatch, pcs=_pcs())
    assert len(writes.calls) == n                                                # nichts mehr zu tun


def test_unlink_restores_first_and_keeps_link_on_failure(client, parent, monkeypatch, writes):
    cid, tok = _setup(client, parent, monkeypatch)
    with SessionLocal() as db:
        nintendo.enable_control(db, db.scalar(select(NintendoConsole.id)))
        db.commit()
    _poll(monkeypatch, pcs=_pcs())
    _fake_fetch(monkeypatch, ([_device(pcs=_pcs("DAILY", "FORCED_TERMINATION", 125))], set()))
    writes.fail = OSError("weg")
    r = client.post("/settings/nintendo/unlink", data={"csrf_token": tok})
    assert r.status_code == 400 and "nicht zurücksetzen" in r.text
    with SessionLocal() as db:
        assert db.scalar(select(NintendoLink)) is not None                       # Verbindung bleibt
    client.post("/settings/nintendo/unlink", data={"csrf_token": tok})
    assert writes.calls[-1][1][0] == ("daily_limit", 120)
    with SessionLocal() as db:
        assert db.scalar(select(NintendoLink)) is None and db.scalar(select(NintendoConsole)) is None


def test_shared_console_is_not_controlled(client, parent, monkeypatch, writes):
    cid, tok = _setup(client, parent, monkeypatch)
    con_id = _console().id
    client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": con_id, "on": "1"})
    other, _ = _child(client, parent, "Lea")
    _assign("p2", other)                                                         # Konsole jetzt geteilt
    assert not _console().control and _console().backup                          # aus, Rücksetzen steht an
    page = client.get("/settings").text
    assert "geteilt – Limit wird nicht gesteuert" in page
    r = client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": con_id, "on": "1"})
    assert r.status_code == 400 and "nicht steuern" in r.text
    _poll(monkeypatch, pcs=_pcs())
    assert all(ops[0][0] != "timer_mode" or ops[0][1] != "DAILY" for _d, ops in writes.calls)
    with SessionLocal() as db:                                                   # beide Kinder zählen ihre Profile
        today = sch.today_local()
        assert nintendo.switch_seconds(db, cid, today) == 2400 and nintendo.switch_seconds(db, other, today) == 300
    r = client.post("/settings/nintendo/control", data={"csrf_token": tok, "console_id": 99999, "on": "1"})
    assert r.status_code == 404


def test_paused_family_lifts_switch_limit(client, parent, monkeypatch, writes):
    from app.models import Family
    cid, tok = _setup(client, parent, monkeypatch)
    with SessionLocal() as db:
        nintendo.enable_control(db, db.scalar(select(NintendoConsole.id)))
        db.get(Family, TEST_FAMILY).paused_at = nintendo.utcnow() - timedelta(minutes=1)
        db.commit()
    _poll(monkeypatch, pcs=_pcs("DAILY", "FORCED_TERMINATION", 45))
    assert writes.calls == [("dev1", [("daily_limit", None)])]


def test_new_switch_minutes_pushed_to_child_devices(client, parent, monkeypatch):
    pushed = []

    async def push(db, changed, source_device):
        pushed.append((changed, source_device))
    monkeypatch.setattr(policy, "push_usage_updates", push)
    cid, tok = _setup(client, parent, monkeypatch)
    today = sch.today_local()
    pushed.clear()
    _poll(monkeypatch, pcs=_pcs())
    assert pushed == []                                                          # unverändert → nichts
    _poll(monkeypatch, pcs=_pcs(), players=[SimpleNamespace(player_id="p1", nickname="Max", playing_time=55,
                                                              apps=[])])
    assert pushed == [({(cid, today)}, None)]
    with SessionLocal() as db:
        pid = db.scalar(select(NintendoPlayer.id).where(NintendoPlayer.player_key == "p1"))
    client.post("/settings/nintendo/assign", data={"csrf_token": tok, "player_id": pid, "child_id": ""})
    assert pushed[-1] == ({(cid, today)}, None)                                  # Zeit zieht beim Kind ab
