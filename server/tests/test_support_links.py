"""Unterstützung (Sponsoring-Links, 0.51): Schalter KIDCTL_SUPPORT_LINKS, Fußzeile und Info-Reiter der Eltern-WebUI,
Hinweis im Mail-Fuß nur für Nutzungsbericht, Newsletter und Einladungen."""

from dataclasses import replace

import pytest

from app import i18n, mailer, web
from app.config import SUPPORT_KOFI_URL, SUPPORT_SPONSORS_URL, load_settings, settings
from conftest import login
from test_operators import admin_login, operator  # noqa: F401  (Fixture)
from test_settings_tabs import saas  # noqa: F401  (Fixture)
from test_support import _grant, _open

FOOT_LINK = 'href="/settings/info#unterstuetzen"'


@pytest.fixture
def links(monkeypatch):
    """Schalter für Web und Mails setzen."""
    def set_(on: bool):
        s = replace(settings, support_links=on)
        monkeypatch.setattr(web, "settings", s)
        monkeypatch.setattr(mailer, "settings", s)
    return set_


@pytest.mark.parametrize("mode, env, expected", [
    ("single", None, True), ("saas", None, False), ("saas", "1", True), ("single", "0", False)])
def test_config_default_by_mode(monkeypatch, mode, env, expected):
    monkeypatch.setenv("KIDCTL_MODE", mode)
    if mode == "saas":
        monkeypatch.setenv("KIDCTL_MASTER_KEY", "x" * 44)
    if env is None:
        monkeypatch.delenv("KIDCTL_SUPPORT_LINKS", raising=False)
    else:
        monkeypatch.setenv("KIDCTL_SUPPORT_LINKS", env)
    assert load_settings().support_links is expected


def test_footer_and_info_on(client, parent, links):
    links(True)
    login(client, parent)
    page = client.get("/").text
    assert FOOT_LINK in page and "☕ kidCTL unterstützen" in page
    info = client.get("/settings/info").text
    assert 'id="unterstuetzen"' in info
    assert f'href="{SUPPORT_KOFI_URL}" target="_blank" rel="noopener"' in info
    assert f'href="{SUPPORT_SPONSORS_URL}" target="_blank" rel="noopener"' in info
    assert "Spende" not in info and "Spende" not in page
    client.cookies.set("kidctl_lang", "en")
    en = client.get("/settings/info", headers={"Accept-Language": "en"}).text
    assert "Support kidCTL" in en and "free for home use" in en and "donat" not in en.lower()


def test_footer_and_info_off(client, parent, links):
    links(False)
    login(client, parent)
    assert FOOT_LINK not in client.get("/").text
    info = client.get("/settings/info").text
    assert 'id="unterstuetzen"' not in info and SUPPORT_KOFI_URL not in info


def test_not_logged_in_or_admin(client, operator, links):  # noqa: F811
    links(True)
    assert FOOT_LINK not in client.get("/login").text
    admin_login(client, operator)
    page = client.get("/admin/info").text
    assert FOOT_LINK not in page and SUPPORT_KOFI_URL not in page and SUPPORT_SPONSORS_URL not in page


def test_not_in_support_view(client, parent, operator, saas, links):  # noqa: F811
    links(True)
    login(client, parent)
    _grant(client)
    client.cookies.clear()
    admin_login(client, operator)
    _open(client)
    page = client.get("/settings/info").text
    assert FOOT_LINK not in page and SUPPORT_KOFI_URL not in page


@pytest.mark.parametrize("name", sorted(mailer.samples()))
@pytest.mark.parametrize("lang", ["de", "en"])
def test_mail_footer_only_in_four_types(client, links, name, lang):
    links(True)
    with i18n.use(lang):
        ctx = mailer.samples()[name]
    r = mailer.render(name, lang, **ctx)
    wanted = name in {"report", "newsletter", "invite", "signup_invite"}
    assert wanted == (name in mailer.SUPPORT_MAIL_TYPES)
    for part in (r.html, r.text):
        assert (SUPPORT_KOFI_URL in part) is wanted and (SUPPORT_SPONSORS_URL in part) is wanted, name
        assert "Spende" not in part and "donat" not in part.lower()
    if wanted:
        if lang == "de":
            assert "Dann unterstütze das Projekt:" in r.html and "kidCTL ist kostenlos und quelloffen. Unterstützen:" in r.text
        else:
            assert "Then support the project:" in r.html and "kidCTL is free and open source. Support it:" in r.text
        assert f'href="{SUPPORT_KOFI_URL}"' in r.html


@pytest.mark.parametrize("name", sorted(mailer.SUPPORT_MAIL_TYPES))
def test_mail_footer_off(client, links, name):
    links(False)
    r = mailer.render(name, "de", **mailer.samples()[name])
    assert SUPPORT_KOFI_URL not in r.html + r.text and SUPPORT_SPONSORS_URL not in r.html + r.text


def test_mail_preview_shows_footer(client, operator, links):  # noqa: F811
    links(True)
    admin_login(client, operator)
    for name in ("report", "invite"):
        r = client.get(f"/admin/mail-preview?type={name}&lang=de")
        assert r.status_code == 200 and SUPPORT_KOFI_URL in r.text
    r = client.get("/admin/mail-preview?type=password_reset&lang=de")
    assert r.status_code == 200 and SUPPORT_KOFI_URL not in r.text
