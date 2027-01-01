"""Aufgaben → Zeit verdienen (K6): Verwaltung, Meldung, Zählung, Bestätigen/Ablehnen, Gutschrift, Obergrenze, Verfall."""

import uuid
from datetime import datetime, time, timedelta

from sqlalchemy import select

from kidctl_common import protocol as p

from app import chores
from app.models import Child, Chore, DayException, Message, WeekdayRule, utcnow
from app.schedule import today_local
from conftest import SessionLocal, recv
from test_chat import connected


def _add(client, tok, child_id, name="Zimmer aufräumen", minutes=15, per_day=1, games=False):
    data = {"csrf_token": tok, "name": name, "minutes": str(minutes), "per_day": str(per_day),
            f"child_{child_id}": "1"}
    if games:
        data["games"] = "1"
    return client.post("/settings/chores", data=data, follow_redirects=False)


def _chore_id(name="Zimmer aufräumen") -> int:
    with SessionLocal() as db:
        return next(c.id for c in db.scalars(select(Chore)) if c.name == name)


def _report(ws, chore_id, day=None, note="", cid=None):
    ws.send_text(p.ChoreDone(client_msg_id=cid or uuid.uuid4().hex, username="max", chore_id=chore_id,
                             day=day or today_local(), note=note).model_dump_json())
    return recv(ws)


def _policy(ws, child_id) -> p.ChildPolicy:
    """Policy, wie der Server sie dem Gerät jetzt schicken würde (``recv`` überspringt gesendete Policies)."""
    from app import policy
    from app.models import Device
    with SessionLocal() as db:
        pol = policy.build_policy(db, db.scalar(select(Device.id)))
    return next(c for c in pol.children if c.id == child_id)


def _decide(client, tok, child_id, mid, action, minutes=""):
    return client.post(f"/children/{child_id}/chores/{mid}",
                       data={"csrf_token": tok, "action": action, "minutes": minutes}, follow_redirects=False)


def _extra(child_id, day):
    with SessionLocal() as db:
        exc = db.scalar(select(DayException).where(DayException.child_id == child_id, DayException.day == day))
        return (exc.extra_minutes, exc.extra_game_minutes) if exc else (0, 0)


def _all_day(child_id):
    """Zeitfenster 00:00–23:59 an allen Tagen, damit „heute noch Zeit übrig“ nicht von der Uhrzeit abhängt."""
    with SessionLocal() as db:
        for r in db.scalars(select(WeekdayRule).where(WeekdayRule.child_id == child_id)):
            r.window_start, r.window_end = time(0, 0), time(23, 59)
        db.commit()


def test_settings_crud_and_policy(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        page = client.get("/settings").text
        assert 'id="aufgaben"' in page and "Noch keine Aufgaben." in page
        assert _add(client, tok, child_id, minutes=0).status_code == 400   # Minuten 1–240
        assert _add(client, tok, child_id, name="  ").status_code == 400
        assert _add(client, tok, child_id).status_code == 303
        cid = _chore_id()
        page = client.get("/settings").text
        assert "Zimmer aufräumen" in page and "höchstens 1× pro Tag" in page
        assert "braucht der Rechner von Max kidCTL 0.50" in page      # Testgerät meldet kein FEATURE_CHORES
        pol = _policy(ws, child_id)
        assert [(c.id, c.name, c.minutes, c.per_day, c.used) for c in pol.chores] == [(cid, "Zimmer aufräumen", 15, 1, 0)]
        assert pol.chore_day == today_local() and pol.chore_left_minutes is None

        r = client.post(f"/settings/chores/{cid}", data={"csrf_token": tok, "name": "Spülmaschine", "minutes": "10",
                                                         "per_day": "2", "games": "1"}, follow_redirects=False)
        assert r.status_code == 303
        with SessionLocal() as db:
            c = db.get(Chore, cid)
            assert (c.name, c.minutes, c.per_day, c.games, c.child_ids) == ("Spülmaschine", 10, 2, True, set())
        assert _policy(ws, child_id).chores == []                    # keinem Kind mehr zugewiesen
        assert client.post(f"/settings/chores/{cid}/delete", data={"csrf_token": tok},
                           follow_redirects=False).status_code == 303
        with SessionLocal() as db:
            assert db.get(Chore, cid).archived_at is not None
        assert client.post(f"/settings/chores/{cid}", data={"csrf_token": tok, "name": "x", "minutes": "5"},
                           follow_redirects=False).status_code == 404


def test_report_count_reject_and_approve_today(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        _all_day(child_id)
        _add(client, tok, child_id)
        cid = _chore_id()
        ack = _report(ws, cid, note="auch den Flur")
        msg = recv(ws)
        assert ack.ok and msg.kind == "chore_done" and msg.status == "pending" and msg.chore_name == "Zimmer aufräumen"
        assert msg.requested_minutes == 15 and msg.body == "auch den Flur" and msg.request_day == today_local()
        assert _policy(ws, child_id).chores[0].used == 1
        again = _report(ws, cid)                                       # 1× pro Tag: offene Meldung zählt
        assert not again.ok and again.error == "chore_unavailable"
        page = client.get(f"/children/{child_id}/chat").text
        assert "Aufgabe erledigt:" in page and "Bestätigen" in page and "auch den Flur" in page

        assert _decide(client, tok, child_id, ack.message_id, "reject").status_code == 303
        assert recv(ws).status == "rejected"
        assert _extra(child_id, today_local()) == (0, 0)
        assert _policy(ws, child_id).chores[0].used == 0               # abgelehnt zählt nicht
        ack2 = _report(ws, cid)
        recv(ws)
        assert ack2.ok
        assert _decide(client, tok, child_id, ack2.message_id, "approve", "20").status_code == 303   # angepasst
        upd = recv(ws)
        assert (upd.status, upd.approved_minutes, upd.credit_day, upd.credit_capped) == ("approved", 20, today_local(), False)
        assert _extra(child_id, today_local()) == (20, 0)
        assert _decide(client, tok, child_id, ack2.message_id, "reject").status_code == 400   # schon entschieden
        assert "+20 min heute" in client.get(f"/children/{child_id}").text
        assert 'id="aufgaben"' in client.get(f"/children/{child_id}/stats").text


def test_after_window_credit_goes_to_tomorrow():
    with SessionLocal() as db:
        child = Child(name="Lena")
        db.add(child)
        db.flush()
        for d in range(7):
            db.add(WeekdayRule(child_id=child.id, weekday=d, quota_minutes=60, window_start=time(8), window_end=time(20)))
        db.commit()
        day = today_local()
        assert chores.credit_day(db, child, datetime.combine(day, time(19, 0))) == day
        assert chores.credit_day(db, child, datetime.combine(day, time(20, 30))) == day + timedelta(days=1)
        assert chores.credit_day(db, child, datetime.combine(day, time(6, 0))) == day       # Fenster kommt noch
        db.add(DayException(child_id=child.id, day=day, extra_minutes=0, window_end_override=time(21)))
        db.commit()
        assert chores.credit_day(db, child, datetime.combine(day, time(20, 30))) == day


def test_games_cap_once_and_expiry(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        _all_day(child_id)
        with SessionLocal() as db:
            for r in db.scalars(select(WeekdayRule).where(WeekdayRule.child_id == child_id)):
                r.game_minutes = 30
            db.get(Child, child_id).chore_cap_minutes = 25
            db.commit()
        _add(client, tok, child_id, name="Auto waschen", minutes=20, per_day=0, games=True)
        _add(client, tok, child_id, name="Müll", minutes=10, per_day=3)
        once, trash = _chore_id("Auto waschen"), _chore_id("Müll")
        assert _policy(ws, child_id).chore_left_minutes == 25

        a = _report(ws, once)
        recv(ws)
        _decide(client, tok, child_id, a.message_id, "approve")
        upd = recv(ws)
        assert (upd.approved_minutes, upd.credit_capped) == (20, False)
        assert _extra(child_id, today_local()) == (20, 20)                 # auch Spielzeit
        with SessionLocal() as db:
            assert db.get(Chore, once).archived_at is not None             # einmalig → archiviert
        assert not _report(ws, once).ok
        pol = _policy(ws, child_id)
        assert [c.id for c in pol.chores] == [trash] and pol.chore_left_minutes == 5

        b = _report(ws, trash)
        recv(ws)
        _decide(client, tok, child_id, b.message_id, "approve")
        upd = recv(ws)
        assert (upd.approved_minutes, upd.credit_capped) == (5, True)       # gekappt auf die Obergrenze
        assert "gekappt" in client.get(f"/children/{child_id}/chat").text
        assert _extra(child_id, today_local()) == (25, 20)                 # Müll zählt nicht für Spiele

        c = _report(ws, trash)
        recv(ws)
        with SessionLocal() as db:
            db.get(Message, c.message_id).created_at = utcnow() - timedelta(days=chores.EXPIRE_DAYS + 1)
            db.commit()
            assert [m.id for m in chores.expire(db)] == [c.message_id]
            assert db.get(Message, c.message_id).status == "expired"
        assert _decide(client, tok, child_id, c.message_id, "approve").status_code == 400


def test_cap_setting_and_foreign_ids(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        r = client.post(f"/children/{child_id}/chore-cap", data={"csrf_token": tok, "cap": "30"}, follow_redirects=False)
        assert r.status_code == 303
        with SessionLocal() as db:
            assert db.get(Child, child_id).chore_cap_minutes == 30
        client.post(f"/children/{child_id}/chore-cap", data={"csrf_token": tok, "cap": ""})
        with SessionLocal() as db:
            assert db.get(Child, child_id).chore_cap_minutes is None
        assert client.post(f"/children/{child_id}/chore-cap", data={"csrf_token": tok, "cap": "x"}).status_code == 400
        assert _decide(client, tok, child_id, 999999, "approve").status_code == 404
        _add(client, tok, child_id)
        ws.send_text(p.ChoreDone(client_msg_id=uuid.uuid4().hex, username="gast", chore_id=_chore_id(),
                                 day=today_local()).model_dump_json())
        ack = recv(ws)
        assert not ack.ok and ack.error == "user_not_mapped"
        assert not _report(ws, 999999).ok


def test_clearing_chat_keeps_daily_cap_and_count(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        _all_day(child_id)
        with SessionLocal() as db:
            db.get(Child, child_id).chore_cap_minutes = 15
            db.add(Message(child_id=child_id, from_child=True, body="weg"))
            db.commit()
        _add(client, tok, child_id)
        cid = _chore_id()
        mid = _report(ws, cid, note="geheim").message_id
        recv(ws)
        _decide(client, tok, child_id, mid, "approve")
        r = client.post(f"/children/{child_id}/chat/clear", data={"csrf_token": tok})
        assert "weil sie noch zählen" in r.text and "geheim" not in r.text and "weg</" not in r.text
        with SessionLocal() as db:
            (left,) = db.scalars(select(Message)).all()
            assert (left.id, left.body, left.approved_minutes) == (mid, "", 15)
            assert chores.left_minutes(db, db.get(Child, child_id), left.credit_day) == 0
            assert not chores.available(db, child_id, db.get(Chore, cid), today_local())   # 1× pro Tag bleibt verbraucht
            left.request_day = left.credit_day = today_local() - timedelta(days=chores.EXPIRE_DAYS + 1)
            db.commit()
        client.post(f"/children/{child_id}/chat/clear", data={"csrf_token": tok})
        with SessionLocal() as db:
            assert db.scalars(select(Message)).all() == []


def test_parallel_approvals_respect_cap(client, parent):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    with connected(client, parent) as (ws, child_id, tok):
        _all_day(child_id)
        with SessionLocal() as db:
            child = db.get(Child, child_id)
            child.chore_cap_minutes = 30
            msgs = [Message(child_id=child_id, from_child=True, kind=chores.KIND, status="pending", requested_minutes=30,
                            request_day=today_local(), chore_name="x") for _ in range(4)]
            db.add_all(msgs)
            db.commit()
            ids, family = [m.id for m in msgs], child.family_id
        from app.tenant import family_session
        gate = Barrier(4)

        def approve(mid):
            with family_session(family) as db:
                msg = db.get(Message, mid)
                gate.wait(5)
                chores.decide(db, msg, parent.id, True)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(approve, ids))
        with SessionLocal() as db:
            assert sum(m.approved_minutes for m in db.scalars(select(Message))) == 30
