"""Familienpause: alle Kinder zugleich sperren, erlaubte Programme, Einzelsperren, Aufheben, alte Agenten, Nintendo."""

from datetime import datetime, timedelta, timezone

import pytest

from app import lock as lk
from app import nintendo
from app.models import Child, utcnow
from conftest import SessionLocal

from test_policy import _policy, _setup, device


def _second(client, tok, name="Mia"):
    client.post("/children", data={"csrf_token": tok, "name": name})
    with SessionLocal() as db:
        return max(c.id for c in db.query(Child))


def _start(client, tok, **kw):
    return client.post("/family-pause", data={"csrf_token": tok, "duration": "30", **kw}, follow_redirects=False)


def _child(cid):
    with SessionLocal() as db:
        c = db.get(Child, cid)
        db.expunge(c)
        return c


def test_pause_locks_all_children_and_ends(client, parent):
    cid, tok = _setup(client, parent)
    assert 'id="familienpause"' not in client.get("/").text        # ein Kind: keine Karte
    other = _second(client, tok)
    assert "Alle Kinder pausieren" in client.get("/").text
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        _policy(ws)
        r = _start(client, tok, grace="5")
        assert r.status_code == 303 and r.headers["location"] == "/"
        pol = _policy(ws).children[0]
        assert pol.locked and pol.lock_grace_seconds == 300 and not pol.lock_free_apps
        left = pol.locked_until - datetime.now(timezone.utc)
        assert timedelta(minutes=29) < left <= timedelta(minutes=30)
        assert lk.is_paused(_child(cid)) and lk.is_paused(_child(other))
        dash = client.get("/").text
        assert "Pause beenden" in dash and "Pause bis" in dash
        assert "Familienpause" in client.get(f"/children/{cid}").text
        client.post("/family-pause/end", data={"csrf_token": tok})
        assert _policy(ws).children[0].locked is False
    assert not lk.is_locked(_child(other))


def test_free_apps_flag_in_policy(client, parent):
    cid, tok = _setup(client, parent)
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        _policy(ws)
        _start(client, tok, duration="", free_apps="1")
        pol = _policy(ws).children[0]
        assert pol.locked and pol.lock_free_apps and pol.locked_until is None
        dash = client.get("/").text
        assert "Pause bis zur Freigabe" in dash and "Programme erlaubt" in dash


def test_single_lock_survives_pause(client, parent):
    cid, tok = _setup(client, parent)
    other = _second(client, tok)
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        _policy(ws)
        client.post(f"/children/{cid}/lock", data={"csrf_token": tok, "duration": "", "grace": "10"})
        _policy(ws)
        _start(client, tok, free_apps="1", grace="2")
        # strenger gewinnt: keine erlaubten Programme, spätestes Ende, Vorwarnzeit der Einzelsperre -> unverändert
        assert lk.is_paused(_child(cid)) and not lk.keeps_free_apps(_child(cid))
        assert lk.lock_end(_child(cid)) is None and lk.grace_minutes(_child(cid)) == 10
        assert lk.keeps_free_apps(_child(other))
        client.post("/family-pause/end", data={"csrf_token": tok})
    assert lk.is_locked(_child(cid)) and not lk.is_locked(_child(other))


def test_unlock_one_child_keeps_others_paused(client, parent):
    cid, tok = _setup(client, parent)
    other = _second(client, tok)
    client.post(f"/children/{cid}/lock", data={"csrf_token": tok, "duration": "60"})
    _start(client, tok)
    client.post(f"/children/{cid}/unlock", data={"csrf_token": tok})
    assert not lk.is_locked(_child(cid)) and lk.is_paused(_child(other))
    assert "Pause beenden" in client.get("/").text


def test_later_end_wins_and_expiry():
    now = utcnow()
    c = Child(name="x", locked=True, locked_until=now + timedelta(minutes=10), lock_grace_minutes=1,
              pause_active=True, pause_until=now + timedelta(minutes=30), pause_free_apps=True, pause_grace_minutes=3)
    assert lk.lock_end(c, now) == now + timedelta(minutes=30) and not lk.keeps_free_apps(c, now)
    later = now + timedelta(minutes=11)
    assert lk.is_locked(c, later) and lk.keeps_free_apps(c, later)
    assert not lk.is_locked(c, now + timedelta(minutes=30))


@pytest.mark.parametrize("bad", [{"duration": "120"}, {"duration": "x"}, {"grace": "-1"}, {"grace": "abc"}])
def test_invalid_input_rejected(client, parent, bad):
    cid, tok = _setup(client, parent)
    assert _start(client, tok, **bad).status_code == 400
    assert not lk.is_locked(_child(cid))


def test_requires_csrf(client, parent):
    cid, _ = _setup(client, parent)
    assert client.post("/family-pause", data={"duration": ""}).status_code in (400, 403)
    assert client.post("/family-pause/end").status_code in (400, 403)
    assert not lk.is_locked(_child(cid))


def test_old_devices_named():
    from types import SimpleNamespace as NS
    devs = [NS(name="alt", protocol_version=3, features="free_apps,trust"), NS(name="nie", protocol_version=0, features=""),
            NS(name="neu", protocol_version=3, features="free_apps,family_pause")]
    assert lk.pause_old_devices(devs) == ["alt"]


def test_nintendo_rest_is_zero_during_pause(client, parent):
    cid, tok = _setup(client, parent)
    _start(client, tok, free_apps="1")
    with SessionLocal() as db:
        assert nintendo.rest_minutes(db, db.get(Child, cid)) == 0
