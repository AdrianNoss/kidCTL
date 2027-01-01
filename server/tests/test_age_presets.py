"""Altersvorlagen: Startwerte je Altersstufe beim Anlegen eines Kindes, danach frei änderbar."""

import asyncio
from datetime import time

import pytest
from sqlalchemy import select

from app import agepresets, applimits, webfilter
from app.models import Child
from app.routes import admin
from conftest import SessionLocal, csrf_from, login

from test_policy import _policy, device

_REAL_FETCH = admin._fetch_and_push
LISTS = {"hagezi-multi", "hagezi-nsfw", "hagezi-gambling"}


@pytest.fixture(autouse=True)
def fetched(monkeypatch):
    """Sperrlisten nicht wirklich laden; merkt sich die angeforderten."""
    calls = []
    admin._fetching.clear()

    async def fake(ids):
        calls.append(set(ids))
    monkeypatch.setattr(admin, "_fetch_and_push", fake)
    return calls


def _create(client, parent, **data):
    login(client, parent)
    tok = csrf_from(client.get("/children").text)
    return client.post("/children", data={"csrf_token": tok, "name": "Mia", **data}, follow_redirects=False), tok


def _state():
    with SessionLocal() as db:
        c = db.scalar(select(Child))
        return (c.id, [(r.quota_minutes, r.game_minutes, r.window_start, r.window_end) for r in c.rules],
                c.web_mode, c.safesearch, c.program_mode, webfilter.child_settings(db, c.id),
                {r.key: r.minutes for r in applimits.limit_rows(db, c.id)})


@pytest.mark.parametrize("preset,week,weekend,mode,ai_blocked,limits", [
    ("6-9", (30, 20, 19), (60, 40, 19), "whitelist", True, {"cat:ai": 0}),
    ("10-12", (60, 30, 20), (90, 60, 20), "blacklist", True, {"cat:ai": 0}),
    ("13-15", (90, 60, 21), (150, 90, 22), "blacklist", False, {"cat:ai": 30}),
    ("16", (150, None, 22), (240, None, 23), "blacklist", False, {}),
])
def test_preset_sets_start_values(client, parent, fetched, preset, week, weekend, mode, ai_blocked, limits):
    r, _tok = _create(client, parent, preset=preset)
    assert r.status_code == 303
    cid, rules, web_mode, safe, program_mode, web, got_limits = _state()
    assert rules == [(q, g, time(8), time(e)) for q, g, e in [week] * 5 + [weekend] * 2]
    assert web_mode == mode and safe and program_mode == "off"
    assert web == {"bundles": {"wikipedia", "anton", "scratch"}, "deny_bundles": {"ai"} if ai_blocked else set(),
                   "allow": [], "deny": [], "lists": LISTS}
    assert got_limits == limits
    assert fetched == ([LISTS] if mode == "blacklist" else [])
    for tab in ("", "/zeiten", "/internet", "/programme"):
        assert client.get(f"/children/{cid}{tab}").status_code == 200


def test_without_preset_as_before(client, parent, fetched):
    _create(client, parent)
    _cid, rules, web_mode, safe, program_mode, web, limits = _state()
    assert rules == [(60, None, time(8), time(20))] * 7
    assert web_mode == "off" and safe and program_mode == "off" and limits == {} and fetched == []
    assert not any(web.values())


def test_values_reach_the_agent_and_stay_editable(client, parent):
    _r, tok = _create(client, parent, preset="6-9")
    cid = _state()[0]
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        pol = _policy(ws).children[0]
        assert pol.web.mode == "whitelist" and "anton.app" in pol.web.allow and "chatgpt.com" not in pol.web.allow
        assert [(x.key, x.minutes) for x in pol.app_limits] == [("cat:ai", 0)]
        # Moduswechsel mit den hinterlegten Häkchen: KI bleibt gesperrt
        client.post(f"/children/{cid}/web", data={"csrf_token": tok, "web_mode": "blacklist", "safesearch": "1",
                                                 "list": sorted(LISTS), "deny_bundle": "ai"})
        assert "chatgpt.com" in _policy(ws).children[0].web.deny
        client.post(f"/children/{cid}/limits/remove", data={"csrf_token": tok, "key": "cat:ai"})
        assert _policy(ws).children[0].app_limits == []
        form = {"csrf_token": tok}
        for g in ("wd", "we"):
            form |= {f"quota_{g}": "45", f"start_{g}": "09:00", f"end_{g}": "18:00", f"games_{g}": ""}
        assert client.post(f"/children/{cid}/schedule", data=form, follow_redirects=False).status_code == 303
        rule = _policy(ws).children[0].rules[0]
        assert rule.quota_minutes == 45 and rule.game_minutes is None


def test_siblings_load_lists_only_once(client, parent, monkeypatch):
    """Zweites Kind, während die Listen noch laden: kein zweiter Abruf; danach sind sie wieder abrufbar."""
    calls, gate = [], asyncio.Event()

    async def slow(ids):
        calls.append(set(ids))
        await gate.wait()
        return set()
    monkeypatch.setattr(admin, "_fetch_and_push", _REAL_FETCH)
    monkeypatch.setattr(webfilter, "refresh_lists", slow)
    _r, tok = _create(client, parent, preset="10-12")
    client.post("/children", data={"csrf_token": tok, "name": "Tom", "preset": "16"})
    assert calls == [LISTS] and admin._fetching == LISTS
    client.portal.call(gate.set)
    client.get("/children")
    assert admin._fetching == set()


def test_unknown_preset_and_duplicate_name(client, parent):
    r, tok = _create(client, parent, preset="99")
    assert r.status_code == 400
    with SessionLocal() as db:
        assert db.scalar(select(Child)) is None
    client.post("/children", data={"csrf_token": tok, "name": "Mia", "preset": "16"})
    r = client.post("/children", data={"csrf_token": tok, "name": "Mia", "preset": "13-15"})
    assert r.status_code == 400 and 'value="13-15" selected' in r.text and 'value="Mia"' in r.text
    with SessionLocal() as db:
        assert len(db.scalars(select(Child)).all()) == 1


def test_form_lists_all_presets(client, parent):
    login(client, parent)
    page = client.get("/children").text
    assert all(f'value="{p}"' in page for p in agepresets.PRESETS)
    assert "Ohne Vorlage" in page
