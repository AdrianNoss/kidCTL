"""Internationalisierung: Vollständigkeit der Kataloge (Englisch, Spanisch), Sprachwahl, Formate, Profil,
Umschalter, Rückfall auf Englisch."""

from datetime import date, datetime
from pathlib import Path

import pytest

from kidctl_common import i18n as core
from kidctl_common.i18n_check import extract_jinja, extract_python, problems, unused

from conftest import SessionLocal
from app.models import Parent
from conftest import csrf_from, login

APP = Path(__file__).resolve().parents[1] / "app"
PO = {lang: APP / "locale" / f"{lang}.po" for lang in ("en", "es")}


def _msgids():
    files = [f for f in APP.rglob("*.py")] + [APP.parents[1] / "common" / "kidctl_common" / "applimits.py"]
    return extract_python(files) | extract_jinja(APP / "templates")


@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_text_has_translation(lang):
    assert problems(PO[lang], _msgids()) == []


@pytest.mark.parametrize("lang", ["en", "es"])
def test_no_stale_translations(lang):
    assert unused(PO[lang], _msgids()) == []


def test_language_rules():
    assert core.normalize("de_DE.UTF-8") == "de" and core.normalize("de-AT") == "de"
    assert core.normalize("es-AR") == "es" and core.normalize("es_MX.UTF-8") == "es"
    assert core.normalize("es-419") == "es" and core.normalize("es:de") == "es"
    assert core.normalize("en_US.UTF-8") == "en" and core.normalize("fr_FR") == "en"
    assert core.normalize("") == "en" and core.normalize("C") == "en" and core.normalize("de:en") == "de"
    assert core.from_accept_language("en-US,en;q=0.9,de;q=0.8") == "en"
    assert core.from_accept_language("es-AR,es;q=0.9,en;q=0.8") == "es"
    assert core.from_accept_language("fr-FR,de;q=0.9") == "en"                       # bevorzugt: Französisch
    assert core.from_accept_language("de;q=0.7,en;q=0.3") == "de"
    assert core.from_accept_language("de;q=0.3,es;q=0.9") == "es"
    assert core.from_accept_language(None) == "en"
    assert core.from_environ({"LANG": "es_MX.UTF-8"}) == "es"
    assert core.from_environ({"LANG": "de_DE.UTF-8", "LC_MESSAGES": "en_GB.UTF-8"}) == "en"
    assert core.from_environ({"LANGUAGE": "de:en", "LANG": "en_US.UTF-8"}) == "de"
    assert core.from_environ({"LANGUAGE": "es_ES", "LANG": "de_DE.UTF-8"}) == "es"
    # Plasma: Formate deutsch, Sprache englisch -> LANGUAGE gewinnt (wie gettext)
    assert core.from_environ({"LANG": "de_DE.UTF-8", "LC_MESSAGES": "de_DE.UTF-8", "LANGUAGE": "en_US"}) == "en"
    assert core.from_environ({"LC_ALL": "C", "LANGUAGE": "de_DE"}) == "en"            # C-Locale: LANGUAGE zählt nicht
    assert core.from_environ({"LANGUAGE": "de"}) == "de"
    assert core.from_environ({}) is None


def test_langids():
    assert core.language_of_langid(0x0407) == "de" and core.language_of_langid(0x0C0A) == "es"
    assert core.language_of_langid(0x0409) == "en" and core.language_of_langid(0x040C) == "en"


def test_formats():
    d, dt = date(2026, 10, 20), datetime(2026, 10, 20, 14, 3)
    assert core.fmt_date(d, with_weekday=True, lang="de") == "Di 20.10.2026"
    assert core.fmt_date(d, with_weekday=True, lang="en") == "Tue 20 Oct 2026"
    assert core.fmt_date(d, with_weekday=True, lang="es") == "mar 20/10/2026"
    assert core.fmt_date(d, year=False, lang="de") == "20.10." and core.fmt_date(d, year=False, lang="en") == "20 Oct"
    assert core.fmt_date(d, year=False, lang="es") == "20/10"
    assert core.fmt_datetime(dt, lang="de") == "20.10.2026 14:03" and core.fmt_datetime(dt, lang="en") == "20 Oct 2026, 14:03"
    assert core.fmt_datetime(dt, lang="es") == "20/10/2026 14:03"
    assert [core.fmt_minutes(m, lang="de") for m in (45, 80, 120)] == ["0:45 h", "1:20 h", "2:00 h"]
    assert [core.fmt_minutes(m, lang="en") for m in (45, 80, 120)] == ["45 min", "1 h 20 min", "2 h"]
    assert [core.fmt_minutes(m, lang="es") for m in (45, 80, 120)] == ["45 min", "1 h 20 min", "2 h"]
    assert core.fmt_percent(25, signed=True, lang="de") == "+25 %" and core.fmt_percent(-3, lang="en") == "-3%"
    assert core.fmt_percent(25, signed=True, lang="es") == "+25 %"
    assert core.weekday(d, lang="es") == "mar" and core.month_name(10, lang="es") == "octubre"


def test_po_parser():
    single, plural = core.parse_po('msgid ""\nmsgstr "Language: en\\n"\n\n#, fuzzy\nmsgid "A"\nmsgstr "B"\n\n'
                                   'msgid "Zeile"\n"n zwei"\nmsgstr "line"\n" two \\"q\\""\n\n'
                                   'msgid "{n} Tag"\nmsgid_plural "{n} Tage"\nmsgstr[0] "{n} day"\nmsgstr[1] "{n} days"\n')
    assert single == {"Zeilen zwei": 'line two "q"'} and plural == {"{n} Tag": ("{n} day", "{n} days")}
    with core.use("en"):
        assert core.ngettext("{n} Apfel", "{n} Äpfel", 2) == "{n} Äpfel"     # nicht im Katalog: unverändert


def test_browser_language_and_switch(client, parent):
    en = {"Accept-Language": "en-US,en;q=0.9"}
    page = client.get("/login", headers=en).text
    assert "Sign in" in page and 'lang="en"' in page and "Forgot password?" in page
    assert "Anmelden" in client.get("/login").text                                   # Test-Client: deutsch
    r = client.get("/lang/de?next=/reset", headers=en, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/reset"
    assert "Passwort vergessen" in client.get("/reset", headers=en).text             # Cookie schlägt Browser
    assert client.get("/lang/en?next=//evil.example", follow_redirects=False).headers["location"] == "/login"


def test_missing_spanish_string_falls_back_to_english():
    """Fehlende spanische Übersetzung zeigt Englisch (nie Deutsch)."""
    saved = dict(core._catalogs["en"])
    core._catalogs["en"]["Nur im englischen Katalog"] = "English only"
    try:
        with core.use("es"):
            assert core.gettext("Nur im englischen Katalog") == "English only"
    finally:
        core._catalogs["en"].clear()
        core._catalogs["en"].update(saved)


def test_spanish_browser_language_and_switch(client):
    es = {"Accept-Language": "es-AR,es;q=0.9,en;q=0.8"}
    page = client.get("/login", headers=es).text
    assert 'lang="es"' in page and "Español" in page and "Contraseña" in page
    assert "Passwort" not in page and "Password" not in page
    r = client.get("/lang/es?next=/login", headers={"Accept-Language": "de"}, follow_redirects=False)
    assert r.status_code == 303
    assert 'lang="es"' in client.get("/login", headers={"Accept-Language": "de"}).text   # Cookie schlägt Browser


def test_spanish_profile_and_pages(client, parent):
    client.headers["Accept-Language"] = "es-ES,es;q=0.9"
    login(client, parent)
    page = client.get("/profile").text
    assert "Idioma" in page and "Español" in page and "Automático (navegador)" in page
    r = client.post("/profile", data={"csrf_token": csrf_from(page), "username": "mama", "display_name": "",
                                      "email": "", "language": "es"}, follow_redirects=True)
    assert "Perfil guardado." in r.text
    with SessionLocal() as db:
        from app.i18n import parent_language
        p = db.get(Parent, parent.id)
        assert p.language == "es" and parent_language(p) == "es"
    for url, text in [("/", "Resumen"), ("/children", "Añadir hijo"), ("/devices", "Añadir dispositivo")]:
        page = client.get(url).text
        assert text in page, url
        assert "Bildschirmzeit" not in page and "Overview" not in page, url


def test_profile_language_and_detected(client, parent):
    client.headers["Accept-Language"] = "en-GB,en;q=0.9"
    login(client, parent)
    with SessionLocal() as db:
        assert db.get(Parent, parent.id).detected_language == "en"
    page = client.get("/profile").text
    assert "Language" in page and "Automatic (browser)" in page
    r = client.post("/profile", data={"csrf_token": csrf_from(page), "username": "mama", "display_name": "",
                                      "email": "", "language": "de"}, follow_redirects=True)
    assert "Profil gespeichert." in r.text and "Sprache" in r.text                    # fest Deutsch trotz Browser
    with SessionLocal() as db:
        p = db.get(Parent, parent.id)
        assert p.language == "de"
        from app.i18n import parent_language
        assert parent_language(p) == "de"
        p.language = ""
        db.commit()
        assert parent_language(db.get(Parent, parent.id)) == "en"                     # zuletzt erkannt
    assert "Overview" in client.get("/").text


def test_english_pages_render(client, parent):
    client.headers["Accept-Language"] = "en"
    login(client, parent)
    tok = csrf_from(client.get("/children").text)
    client.post("/children", data={"name": "Max", "csrf_token": tok})
    for url, text in [("/", "Overview"), ("/children", "Add child"), ("/children/1", "left today"), ("/children/1/zeiten", "Weekly schedule"),
                      ("/children/1/internet", "Web filter"), ("/children/1/programme", "App control"),
                      ("/children/1/stats", "Screen time per day"), ("/children/1/protokoll", "Activity log"),
                      ("/children/1/protokoll?kind=game", "Games"), ("/children/1/chat", "No messages yet."),
                      ("/devices", "Add device"), ("/parents", "Parent accounts"), ("/settings", "Settings"),
                      ("/settings/benachrichtigungen", "Usage report by email"), ("/settings/report/preview", "Weekly report")]:
        r = client.get(url)
        assert r.status_code == 200 and text in r.text, url
        assert "Bildschirmzeit" not in r.text and "Speichern" not in r.text, url


def test_mail_and_push_in_parent_language(client, parent, monkeypatch):
    from datetime import date as d
    from app import accounts, mail, push, report
    from app.config import Settings
    with SessionLocal() as db:
        p = db.get(Parent, parent.id)
        p.email, p.language = "mama@example.org", "en"
        db.commit()
        subject, text, html = report.render(db, p, report.last_period("weekly", d(2026, 10, 19)))
        assert subject == "KidCTL: Weekly report 12 Oct–18 Oct 2026" and "Hello mama," in text and 'lang="en"' in html
        p.language = ""
        db.commit()
        assert "Wochenbericht 12.10.–18.10.2026" in report.render(db, p, report.last_period("weekly", d(2026, 10, 19)))[0]

        sent = []
        monkeypatch.setattr(mail, "send", lambda to, subject, body, html=None, **kw: sent.append((subject, body)) or True)
        p.detected_language = "en"
        db.commit()
        accounts.start_password_reset(db, "mama")
        assert sent[-1][0] == "KidCTL: Reset password" and "a new password was requested" in sent[-1][1]

    payloads = []
    monkeypatch.setattr(Settings, "push_enabled", property(lambda s: True))
    monkeypatch.setattr(push, "_send_one", lambda sub, payload: payloads.append(payload) or True)
    from app.models import PushSubscription
    with SessionLocal() as db:
        db.add(PushSubscription(parent_id=parent.id, endpoint="https://push.example/1", p256dh="x", auth="y"))
        db.commit()
    assert push.send_to_parents_sync(lambda: core.gettext("Gerät „{name}“ offline").format(name="PC"), "x", family_id=1) == 1
    assert '"title": "Device \\u201cPC\\u201d offline"' in payloads[0]
