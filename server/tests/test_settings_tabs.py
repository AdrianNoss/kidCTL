"""Einstellungen als Reiter (0.51): Inhalt je Reiter, Rechte, Umleitungen nach dem Speichern, Warnpunkt."""

from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import backup, web
from app.config import Settings
from app.models import Family, utcnow
from conftest import add_parent, csrf_from, login, platform_db
from test_operators import admin_login, operator  # noqa: F401  (Fixture)
from test_support import _grant, _open

WARN = "Hier ist etwas zu tun"


@pytest.fixture
def saas(monkeypatch):
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    monkeypatch.setitem(web.templates.env.globals, "SAAS", True)


@pytest.fixture
def no_backup_alarm(monkeypatch):
    monkeypatch.setattr(backup, "backups", lambda: [])
    monkeypatch.setattr(backup, "last_error", lambda: None)


def _order(page: str, *ids: str) -> bool:
    pos = [page.index(f'id="{i}"') for i in ids]
    return pos == sorted(pos)


def _active(page: str) -> str:
    """Beschriftung des aktiven Reiters."""
    part = page.split('class="tab active" aria-current="page">', 1)[1]
    return part.split("<", 1)[0].strip()


def test_tabs_self_hosted(client, parent, no_backup_alarm):
    login(client, parent)
    for url in ("/settings", "/settings/familie"):
        page = client.get(url).text
        assert _active(page) == "Familie" and _order(page, "aufgaben", "ferien", "datentraeger")
        assert 'id="bericht"' not in page and 'id="data"' not in page and 'id="info"' not in page
    page = client.get("/settings/benachrichtigungen").text
    assert _active(page) == "Benachrichtigungen" and "Push-Benachrichtigungen" in page and 'id="bericht"' in page
    assert 'id="newsletter"' not in page and "nur für dich" in page and "ganze Familie" not in page
    page = client.get("/settings/konto").text
    assert _active(page) == "Konto &amp; Daten" and _order(page, "family", "data", "backup")
    assert 'id="abo"' not in page and 'id="support"' not in page and 'id="aufgaben"' not in page
    page = client.get("/settings/info").text
    assert _active(page) == "Info" and 'id="info"' in page and 'id="ferien"' not in page
    assert client.get("/settings/nix").status_code == 404
    assert client.get("/settings/familie", follow_redirects=False).status_code == 200


def test_tabs_saas(client, parent, saas):
    _family(plan="free")
    login(client, parent)
    page = client.get("/settings/benachrichtigungen").text
    assert _order(page, "push", "bericht", "newsletter") and "ganze Familie" in page
    page = client.get("/settings/konto").text
    assert _order(page, "family", "abo", "support", "data") and 'id="backup"' not in page
    assert "Familie endgültig löschen" in page and WARN not in page


def test_non_owner_sees_tabs_read_only(client, parent):
    papa = add_parent(username="papa")
    login(client, papa)
    page = client.get("/settings/konto").text
    assert 'action="/settings/family"' not in page and 'action="/settings/export"' not in page
    assert "Export, Import und Löschen der Familie: nur der Inhaber." in page
    assert 'action="/settings/vacations"' in client.get("/settings/familie").text   # Ferien: alle Eltern


def test_save_redirects_to_tab(client, parent, no_backup_alarm):
    login(client, parent)
    tok = csrf_from(client.get("/settings").text)
    cases = [
        ("/settings/family", {"name": "Muster"}, "/settings/konto?saved=family#family"),
        ("/settings/vacations", {"name": "Herbst", "first_day": (date.today() + timedelta(days=30)).isoformat(),
                                 "last_day": (date.today() + timedelta(days=35)).isoformat()},
         "/settings/familie?saved=vacation#ferien"),
        ("/settings/holidays", {"region": "DE:BY", "as_weekday": "6"}, "/settings/familie?saved=holidays#ferien"),
        ("/settings/chores", {"name": "Müll", "minutes": "10", "per_day": "1"}, "/settings/familie?saved=chores#aufgaben"),
        ("/settings/report", {"interval": ""}, "/settings/benachrichtigungen?saved=report#bericht"),
    ]
    for url, data, location in cases:
        r = client.post(url, data={"csrf_token": tok, **data}, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (303, location), url
        page = client.get(location).text
        assert "Gespeichert." in page or "Nutzungsbericht gespeichert." in page
    r = client.post("/settings/vacations", data={"csrf_token": tok, "name": "x", "first_day": "kaputt", "last_day": ""})
    assert r.status_code == 400 and _active(r.text) == "Familie"                       # Fehler: im selben Reiter
    r = client.post("/settings/export", data={"csrf_token": tok, "current_password": "falsch"})
    assert r.status_code == 400 and _active(r.text) == "Konto &amp; Daten"


def test_saas_redirects_to_tab(client, parent, saas):
    login(client, parent)
    tok = csrf_from(client.get("/settings").text)
    r = client.post("/settings/newsletter", data={"csrf_token": tok, "subscribe": "1"}, follow_redirects=False)
    assert r.headers["location"] == "/settings/benachrichtigungen?saved=newsletter#newsletter"
    r = client.post("/settings/support", data={"csrf_token": tok, "hours": 1}, follow_redirects=False)
    assert r.headers["location"] == "/settings/konto#support"


def test_warn_flag_self_hosted(client, parent, monkeypatch, no_backup_alarm):
    login(client, parent)
    assert WARN not in client.get("/settings").text                                  # noch kein Backup: kein Alarm
    monkeypatch.setattr(backup, "last_error", lambda: "Platte voll")
    for tab in ("familie", "info"):
        assert WARN in client.get(f"/settings/{tab}").text                             # auf jedem Reiter sichtbar
    monkeypatch.setattr(backup, "last_error", lambda: None)
    old = SimpleNamespace(at=utcnow() - timedelta(days=3), size=10, path=Path("kidctl-alt.dump"))
    monkeypatch.setattr(backup, "backups", lambda: [old])
    page = client.get("/settings/konto").text
    assert WARN in page and "veraltet" in page
    monkeypatch.setattr(backup, "backups", lambda: [SimpleNamespace(at=utcnow(), size=10, path=Path("neu.dump"))])
    assert WARN not in client.get("/settings").text


def _family(**kw):
    with platform_db() as db:
        f = db.get(Family, 1)
        for k, v in kw.items():
            setattr(f, k, v)
        db.commit()


def test_warn_flag_saas(client, parent, saas):
    _family(plan="standard", billing_status="active", paid_until=utcnow() + timedelta(days=300))
    login(client, parent)
    assert WARN in client.get("/settings").text                                       # Rechnungsangaben fehlen
    _family(plan="free")
    assert WARN not in client.get("/settings").text
    _family(plan="standard", billing_status="canceled", paid_until=utcnow() - timedelta(days=60))
    page = client.get("/settings").text
    assert WARN in page and "/settings/konto#abo" in page                              # pausiert: Banner bleibt


def test_support_view_hides_personal_report(client, parent, operator, saas):  # noqa: F811
    login(client, parent)
    _grant(client)
    client.cookies.clear()
    admin_login(client, operator)
    _open(client)
    page = client.get("/settings/benachrichtigungen").text
    assert "in der Support-Ansicht nicht sichtbar" in page and 'action="/settings/report"' not in page
    assert client.get("/settings/report/preview").status_code == 403
    assert client.get("/settings/konto").status_code == 200
