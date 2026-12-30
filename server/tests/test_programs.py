"""Programm-Whitelist (Server): Katalog, Freigaben -> Policy, Sperrprotokoll."""

from datetime import datetime, timezone

from sqlalchemy import select

from kidctl_common import protocol as p

from conftest import SessionLocal
from app.models import BlockedEvent, DeviceApp

from conftest import recv
from test_policy import _policy, _setup, device

APPS = [p.AppEntry(key="exe:/usr/lib/firefox/firefox", name="Firefox", icon="firefox",
                   desktop_id="firefox.desktop"),
        p.AppEntry(key="flatpak:org.tuxpaint.Tuxpaint", name="Tux Paint", desktop_id="org.tuxpaint.Tuxpaint.desktop"),
        p.AppEntry(key="exe:/usr/bin/konsole", name="Konsole")]


def _sync(ws):
    ws.send_text(p.Ping().model_dump_json())
    while not isinstance(recv(ws, keep_policy=True), p.Pong):
        pass


def test_catalog_selection_and_policy(client, parent):
    cid, tok = _setup(client, parent)
    with device(client, tok, "pc", map_to=cid) as (ws, dev_id):
        pol = _policy(ws)
        assert pol.children[0].program_mode == "off" and pol.children[0].allowed_programs == []
        ws.send_text(p.ReportApps(apps=APPS).model_dump_json())
        _sync(ws)
        page = client.get(f"/children/{cid}/programme").text
        assert "Firefox" in page and "Tux Paint" in page and "Konsole" in page

        r = client.post(f"/children/{cid}/programs", data={
            "csrf_token": tok, "program_mode": "enforce",
            "app": ["exe:/usr/lib/firefox/firefox", "flatpak:org.tuxpaint.Tuxpaint", "javascript:boese"]},
            follow_redirects=False)
        assert r.status_code == 303
        pol = _policy(ws)
        assert pol.children[0].program_mode == "enforce"
        assert pol.children[0].allowed_programs == ["exe:/usr/lib/firefox/firefox", "flatpak:org.tuxpaint.Tuxpaint"]

        # Abwahl -> Policy ohne Firefox; ungültiger Modus abgelehnt
        client.post(f"/children/{cid}/programs", data={"csrf_token": tok, "program_mode": "audit",
                                                       "app": ["flatpak:org.tuxpaint.Tuxpaint"]})
        pol = _policy(ws)
        assert pol.children[0].program_mode == "audit"
        assert pol.children[0].allowed_programs == ["flatpak:org.tuxpaint.Tuxpaint"]
        assert client.post(f"/children/{cid}/programs",
                           data={"csrf_token": tok, "program_mode": "x"}).status_code == 400

        # Neuer Bericht ersetzt den alten; freigegebene, aber deinstallierte App bleibt sichtbar
        ws.send_text(p.ReportApps(apps=APPS[:1]).model_dump_json())
        _sync(ws)
        with SessionLocal() as db:
            assert [a.key for a in db.scalars(select(DeviceApp))] == [APPS[0].key]
        assert "nicht mehr installiert" in client.get(f"/children/{cid}/programme").text


def test_blocked_log(client, parent):
    cid, tok = _setup(client, parent)
    with device(client, tok, "pc", users=("max", "papa"), map_to=cid) as (ws, _):
        _policy(ws)
        now = datetime.now(timezone.utc)
        ws.send_text(p.BlockedReport(events=[
            p.BlockedEvent(username="max", at=now, key="exe:/usr/bin/konsole", name="Konsole"),
            p.BlockedEvent(username="max", at=now, key="exe:/usr/bin/bash", name="bash",
                           detail="interaktive Shell", audit=True),
            p.BlockedEvent(username="papa", at=now, key="exe:/usr/bin/x", name="X"),  # nicht zugeordnet
        ]).model_dump_json())
        _sync(ws)
        with SessionLocal() as db:
            events = db.scalars(select(BlockedEvent)).all()
            assert {e.username for e in events} == {"max"} and len(events) == 2
            assert all(e.at.tzinfo is None for e in events)
        page = client.get(f"/children/{cid}").text
        assert "Konsole" in page and "interaktive Shell" in page and "nur protokolliert" in page


def test_catalog_grouped_by_category(client, parent):
    from app import programs
    cid, tok = _setup(client, parent)
    apps = [p.AppEntry(key="exe:/usr/bin/supertux2", name="SuperTux", categories=["Game", "ArcadeGame"]),
            p.AppEntry(key="exe:/usr/bin/gcompris", name="GCompris", categories=["Education", "Game"]),
            p.AppEntry(key="exe:/usr/bin/systemsettings", name="Systemeinstellungen", categories=["Qt", "KDE", "Settings"]),
            p.AppEntry(key="exe:/usr/bin/firefox", name="Firefox", categories=["Network", "WebBrowser"]),
            p.AppEntry(key="exe:/usr/bin/foo", name="Foo")]
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        _policy(ws)
        ws.send_text(p.ReportApps(apps=apps).model_dump_json())
        _sync(ws)
        with SessionLocal() as db:
            assert db.scalar(select(DeviceApp.categories).where(DeviceApp.name == "SuperTux")) == "Game;ArcadeGame"
            groups = programs.grouped_catalog(programs.catalog_for_child(db, cid))
        assert [(g, [a.name for a in a_]) for g, _l, a_ in groups] == [
            ("game", ["GCompris", "SuperTux"]),          # Spiel-Kategorie gewinnt vor Lernen
            ("internet", ["Firefox"]),
            ("system", ["Systemeinstellungen"]),
            ("other", ["Foo"])]
        page = client.get(f"/children/{cid}/programme").text
        assert 'data-group="game" open' in page and 'data-group="internet">' in page   # nur Spiele aufgeklappt
        assert "0 von 2 erlaubt" in page and "Programm suchen" in page


def test_games_listed_under_games():
    """Als Spiel markierte Programme (auch eigene) stehen unter „Spiele“; nicht mehr installierte bleiben dort."""
    from app.programs import CatalogEntry, grouped_catalog
    E = CatalogEntry
    groups = grouped_catalog([
        E("exe:/usr/bin/firefox", "Firefox", 1, True, group="internet"),
        E("exe:/usr/bin/hearthstone", "Hearthstone", 1, True, group="other", game=True),
        E("exe:/usr/bin/supertux2", "SuperTux", 1, True, group="game", game=True, game_auto=True),
        E("exe:C:\\WoT\\wot.exe", "World of Tanks", 1, True, custom_id=3, game=True),
        E("exe:/usr/bin/git", "Git", 1, True, custom_id=4),
        E("exe:/usr/bin/alt", "alt", 0, True, missing=True, game=True)])
    assert [(g, [a.name for a in a_]) for g, _l, a_ in groups] == [
        ("custom", ["Git"]),
        ("game", ["Hearthstone", "SuperTux", "World of Tanks"]),
        ("internet", ["Firefox"]),
        ("missing", ["alt"])]


def test_group_for_mapping():
    from app.programs import group_for
    assert group_for("Education;Science") == "education"
    assert group_for("AudioVideo;Player") == "media"
    assert group_for("") == "other" and group_for("X-Unbekannt") == "other"


def test_device_app_categories_migrated(tmp_path):
    from sqlalchemy import create_engine, text
    from app import sqlite_import as migrate
    eng = create_engine(f"sqlite:///{tmp_path}/alt.db")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE device_app (id INTEGER PRIMARY KEY, name VARCHAR(255))"))
        c.execute(text("INSERT INTO device_app (name) VALUES ('alt')"))
    migrate.upgrade_legacy(eng)
    with eng.connect() as c:
        assert c.execute(text("SELECT categories FROM device_app")).scalar() == ""


def test_terminal_group():
    from app.programs import group_for
    assert group_for("Shell") == "terminal"
    assert group_for("Qt;KDE;System;TerminalEmulator") == "terminal"    # Konsole nicht unter „System“


def test_steam_is_one_program_across_platforms(client, parent):
    from app import programs
    cid, tok = _setup(client, parent)
    win = r"exe:C:\Program Files (x86)\Steam\steam.exe"
    fake = r"exe:D:\x\steam.exe"             # Verknüpfung „Steam“ des Kindes auf eine eigene Datei
    apps = [p.AppEntry(key=p.STEAM_KEY, name="Steam", categories=["Game"]), p.AppEntry(key=win, name="Steam"),
            p.AppEntry(key=fake, name="Steam")]
    with device(client, tok, "pc", map_to=cid) as (ws, _):
        _policy(ws)
        ws.send_text(p.ReportApps(apps=apps).model_dump_json())
        _sync(ws)
    with SessionLocal() as db:
        rows = programs.catalog_for_child(db, cid)
        assert [(e.key, e.name, e.allowed, e.game_auto) for e in rows] == [(p.STEAM_KEY, "Steam", False, True)]
        programs.set_allowed(db, cid, {win})              # z. B. über „Freigabe anfragen“ unter Windows
        db.commit()
        assert [(e.key, e.allowed, e.missing) for e in programs.catalog_for_child(db, cid)] == [(p.STEAM_KEY, True, False)]
        assert set(p.STEAM_KEYS) | {win} == set(programs.policy_programs(db, cid))
        programs.set_allowed(db, cid, {p.STEAM_KEY})       # gespeichert über die gemeinsame Zeile
        db.commit()
        keys = programs.policy_programs(db, cid)
        assert set(keys) == set(p.STEAM_KEYS) and fake not in keys and win not in keys
        programs.set_allowed(db, cid, set())
        db.commit()
        assert programs.policy_programs(db, cid) == []


def test_group_for_ai():
    from app.programs import group_for
    assert group_for("", "appx:OpenAI.Codex_2p2nqsd0c76g0") == "ai"
    assert group_for("Utility;Development;Chat", "flatpak:ai.lmstudio.lm-studio") == "ai"   # vor den Kategorien
    assert group_for("Education", "exe:/usr/bin/gcompris-qt") == "education"
