"""Benachrichtigungskanäle (ntfy, Matrix, Webhook): Einstellungen, Rechte, Inhalt ohne Namen, Gruppen, SSRF-Schutz,
Signatur, Drosselung, Status/„gestört“, Verschlüsselung und Export."""

import hashlib
import hmac
import io
import json
import socket
import zipfile
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select, text

from app import channels, mailer
from app.config import Settings, settings
from app.models import NotifyChannel, utcnow
from app.schedule import today_local

from conftest import PASSWORD, SessionLocal, add_parent, csrf_from, login
from test_chat import _request, connected

TAB = "/settings/benachrichtigungen"


@pytest.fixture
def captured(monkeypatch):
    """Alle Kanal-Anfragen mitschneiden; ``status`` steuert die Antwort."""
    class Sent(list):
        pass
    sent = Sent()
    state = {"status": 200}

    def handler(request: httpx.Request):
        sent.append(request)
        return httpx.Response(state["status"])
    monkeypatch.setattr(channels, "_transport", httpx.MockTransport(handler))
    sent.state = state
    return sent


def _add(client, kind, **fields):
    tok = csrf_from(client.get(f"{TAB}?new={kind}").text)
    data = {"csrf_token": tok, "kind": kind, "group_requests": "1", "group_alarms": "1", "group_account": "1"}
    data.update(fields)
    return client.post("/settings/channels", data=data, follow_redirects=False)


def _channel(cid=None) -> NotifyChannel:
    with SessionLocal() as db:
        q = select(NotifyChannel).order_by(NotifyChannel.id.desc())
        ch = db.get(NotifyChannel, cid) if cid else db.scalars(q).first()
        db.expunge(ch)
        return ch


def test_create_edit_delete_without_js(client, parent, captured):
    login(client, parent)
    page = client.get(TAB).text
    assert "Weitere Kanäle" in page and "?new=ntfy" in page
    r = _add(client, "ntfy", label="Handy", topic="kidctl-geheim-123", token="tk_abc")
    assert r.status_code == 303 and "saved=channel" in r.headers["location"]
    ch = _channel()
    assert ch.parent_id == parent.id and ch.kind == "ntfy" and ch.label == "Handy"
    assert json.loads(ch.config) == {"server": "https://ntfy.sh", "topic": "kidctl-geheim-123", "token": "tk_abc"}
    page = client.get(f"{TAB}?edit={ch.id}").text
    assert "tk_abc" not in page                                   # Token nie zurück ins Formular
    tok = csrf_from(page)
    # Bearbeiten: leeres Token behält das alte, Gruppen werden übernommen
    r = client.post(f"/settings/channels/{ch.id}", data={"csrf_token": tok, "label": "Neu", "server": "https://ntfy.sh",
                                                         "topic": "anderes", "group_alarms": "1"},
                    follow_redirects=False)
    assert r.status_code == 303
    ch = _channel(ch.id)
    assert ch.label == "Neu" and json.loads(ch.config)["token"] == "tk_abc" and ch.groups == "alarms"
    # Fehler: ungültiges Topic → 400 mit Meldung, nichts geändert
    r = client.post(f"/settings/channels/{ch.id}", data={"csrf_token": tok, "topic": "a b", "group_alarms": "1"})
    assert r.status_code == 400 and "Topic" in r.text
    r = client.post(f"/settings/channels/{ch.id}/delete", data={"csrf_token": tok}, follow_redirects=False)
    assert r.status_code == 303
    with SessionLocal() as db:
        assert db.scalar(select(NotifyChannel)) is None


def test_validation_and_limit(client, parent, captured):
    login(client, parent)
    assert _add(client, "matrix", homeserver="https://m.example.org", room="#alias:example.org",
                token="x").status_code == 400
    assert _add(client, "matrix", homeserver="https://m.example.org", room="!abc:example.org").status_code == 400
    assert _add(client, "webhook", url="ftp://example.org").status_code == 400
    r = _add(client, "webhook", url="https://example.org/h", group_requests="", group_alarms="", group_account="")
    assert r.status_code == 400 and "Ereignisgruppe" in r.text
    for i in range(channels.MAX_PER_PARENT):
        assert _add(client, "webhook", url=f"https://example.org/{i}").status_code == 303
    r = _add(client, "webhook", url="https://example.org/zu-viel")
    assert r.status_code == 400 and "Höchstens" in r.text


def test_only_own_channels(client, parent, captured):
    """Kanäle gehören einem Elternteil: andere Eltern derselben Familie sehen und ändern sie nicht."""
    login(client, parent)
    _add(client, "webhook", label="Mamas Hook", url="https://example.org/mama")
    ch = _channel()
    papa = add_parent(username="papa", password_hash=parent.password_hash, totp_secret=parent.totp_secret)
    client.cookies.clear()
    login(client, papa)
    page = client.get(TAB).text
    assert "Mamas Hook" not in page and "example.org/mama" not in page
    tok = csrf_from(page)
    for action in ("", "/delete", "/test", "/enable"):
        r = client.post(f"/settings/channels/{ch.id}{action}", data={"csrf_token": tok, "url": "https://x.org",
                                                                     "group_alarms": "1"})
        assert r.status_code == 404, action
    assert client.get(f"{TAB}?edit={ch.id}").text.count("Mamas Hook") == 0
    assert _channel(ch.id).label == "Mamas Hook" and not captured


def test_requires_csrf(client, parent):
    login(client, parent)
    r = client.post("/settings/channels", data={"kind": "webhook", "url": "https://example.org"})
    assert r.status_code == 403


def test_switch_off(client, parent, monkeypatch):
    login(client, parent)
    import dataclasses
    from app.routes import channels as routes, pwa
    off = dataclasses.replace(settings, channels=False)
    for mod in (channels, routes, pwa):
        monkeypatch.setattr(mod, "settings", off)
    assert "Weitere Kanäle" not in client.get(TAB).text
    tok = csrf_from(client.get(TAB).text)
    r = client.post("/settings/channels", data={"csrf_token": tok, "kind": "webhook", "url": "https://example.org",
                                                "group_alarms": "1"})
    assert r.status_code == 404


def test_chat_request_without_names_and_group_filter(client, parent, captured):
    """Verlängerungsanfrage → nur Ereignisart + Link; Kanal ohne Gruppe „Anfragen“ bekommt nichts."""
    with connected(client, parent) as (ws, child_id, tok):
        _add(client, "webhook", url="https://hook.example.org/a")
        _add(client, "ntfy", topic="t1", group_requests="")          # nur Alarme und Konto
        _add(client, "matrix", homeserver="https://m.example.org", room="!r:example.org", token="bot")
        _request(ws, today_local().isoformat(), minutes=30)
    assert len(captured) == 2
    hosts = {r.url.host for r in captured}
    assert hosts == {"hook.example.org", "m.example.org"}
    for r in captured:
        body = r.content.decode()
        assert "Max" not in body and "Hausaufgaben" not in body and "PC" not in body
        assert "Verlängerungsanfrage" in body
        assert f"http://testserver/children/{child_id}/chat#m" in body
    hook = next(r for r in captured if r.url.host == "hook.example.org")
    data = json.loads(hook.content)
    assert set(data) == {"event", "group", "title", "url", "time"}
    assert data["event"] == "extension_request" and data["group"] == "requests"
    assert data["title"] == "KidCTL: neue Verlängerungsanfrage"
    matrix = next(r for r in captured if r.url.host == "m.example.org")
    assert matrix.method == "PUT" and "/rooms/%21r%3Aexample.org/send/m.room.message/" in str(matrix.url)
    assert matrix.headers["authorization"] == "Bearer bot" and json.loads(matrix.content)["msgtype"] == "m.notice"


def test_ntfy_request_and_language(client, parent, captured):
    login(client, parent)
    _add(client, "ntfy", server="https://ntfy.example.org", topic="abc", token="tk")
    with SessionLocal() as db:
        db.execute(text("UPDATE parent SET language = 'en'"))
        db.commit()
    channels.notify(1, "offline", "/devices/3")
    (r,) = captured
    assert str(r.url) == "https://ntfy.example.org/" and r.headers["authorization"] == "Bearer tk"
    data = json.loads(r.content)
    assert data["topic"] == "abc" and data["click"] == "http://testserver/devices/3"
    assert data["message"] == "device offline" and data["tags"] == ["warning"]


def test_webhook_signature(client, parent, captured):
    login(client, parent)
    _add(client, "webhook", url="https://hook.example.org/x", secret="s3cret")
    channels.notify(1, "integrity", "/devices/1")
    (r,) = captured
    ts = r.headers["x-kidctl-timestamp"]
    expected = hmac.new(b"s3cret", ts.encode() + b"." + r.content, hashlib.sha256).hexdigest()
    assert r.headers["x-kidctl-signature"] == f"sha256={expected}"
    assert channels.sign("s3cret", ts, r.content) == expected
    # ohne Geheimnis keine Signatur
    captured.clear()
    ch = _channel()
    tok = csrf_from(client.get(TAB).text)
    client.post(f"/settings/channels/{ch.id}", data={"csrf_token": tok, "url": "https://hook.example.org/x",
                                                     "clear_secret": "1", "group_alarms": "1"})
    channels.notify(1, "integrity", "/devices/1")
    assert "x-kidctl-signature" not in captured[0].headers


def test_test_message_and_status(client, parent, captured):
    login(client, parent)
    _add(client, "webhook", url="https://hook.example.org/x")
    ch = _channel()
    tok = csrf_from(client.get(TAB).text)
    r = client.post(f"/settings/channels/{ch.id}/test", data={"csrf_token": tok}, follow_redirects=False)
    assert "result=ok" in r.headers["location"]
    assert json.loads(captured[0].content)["event"] == "test"
    assert _channel(ch.id).last_ok_at is not None
    page = client.get(r.headers["location"]).text
    assert "Testnachricht zugestellt" in page
    captured.state["status"] = 503
    r = client.post(f"/settings/channels/{ch.id}/test", data={"csrf_token": tok}, follow_redirects=False)
    assert "result=http_503" in r.headers["location"]
    assert "HTTP 503" in client.get(r.headers["location"]).text
    assert _channel(ch.id).last_error == "http_503"


def test_retry_then_broken_after_24h(client, parent, captured, monkeypatch):
    """Fehler: ein Wiederholungsversuch; 24 h ohne Erfolg → gestört, pausiert, eine Mail; Erneut aktivieren."""
    login(client, parent)
    from app.models import Parent
    with SessionLocal() as db:
        p = db.get(Parent, parent.id)
        p.email, p.email_verified_at = "mama@example.org", utcnow()
        db.commit()
    mails = []
    monkeypatch.setattr(Settings, "mail_enabled", property(lambda s: True))
    monkeypatch.setattr(mailer, "send", lambda to, tpl, lang, **ctx: mails.append((to, tpl, lang, ctx)) or True)
    _add(client, "webhook", url="https://hook.example.org/x")
    ch = _channel()
    captured.state["status"] = 500
    channels.notify(1, "offline", "/devices/1")
    assert len(captured) == 2                                   # Versuch + Wiederholung
    ch = _channel(ch.id)
    assert ch.last_error == "http_500" and ch.failing_since is not None and ch.disabled_at is None
    with SessionLocal() as db:
        db.get(NotifyChannel, ch.id).failing_since = utcnow() - timedelta(hours=25)
        db.commit()
    channels.notify(1, "offline", "/devices/1")
    ch = _channel(ch.id)
    assert ch.disabled_at is not None
    assert [(m[0], m[1]) for m in mails] == [("mama@example.org", "channel_broken")]
    assert "Max" not in json.dumps(mails[0][3], default=str)
    # Pausiert: keine Zustellung, keine weitere Mail
    captured.clear()
    channels.notify(1, "offline", "/devices/1")
    assert not captured and len(mails) == 1
    page = client.get(TAB).text
    assert "gestört" in page and "Erneut aktivieren" in page
    tok = csrf_from(page)
    client.post(f"/settings/channels/{ch.id}/enable", data={"csrf_token": tok})
    ch = _channel(ch.id)
    assert ch.disabled_at is None and ch.failing_since is None and ch.last_error == ""
    captured.state["status"] = 200
    channels.notify(1, "offline", "/devices/1")
    assert len(captured) == 1 and _channel(ch.id).last_ok_at is not None


def test_throttle(client, parent, captured, monkeypatch):
    warnings = []
    monkeypatch.setattr(channels.log, "warning", lambda msg, *a: warnings.append(msg % a))
    login(client, parent)
    _add(client, "webhook", url="https://hook.example.org/x")
    for _ in range(channels.RATE_LIMIT + 5):
        channels.notify(1, "offline", "/devices/1")
    assert len(captured) == channels.RATE_LIMIT
    assert sum("gedrosselt" in w for w in warnings) == 1


def _fake_dns(monkeypatch, *addrs):
    def getaddrinfo(host, port, *a, **kw):
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))
                for ip in addrs]
    monkeypatch.setattr(channels.socket, "getaddrinfo", getaddrinfo)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.1.2.3", "192.168.1.5", "172.16.0.1", "169.254.169.254", "::1",
                                "fd00::1", "fe80::1", "224.0.0.1", "100.64.0.1", "0.0.0.0", "::ffff:127.0.0.1"])
def test_ssrf_blocked_in_saas(monkeypatch, ip):
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    _fake_dns(monkeypatch, ip)
    with pytest.raises(channels.ChannelError) as e:
        channels._http("POST", "https://hook.example.org/x", {}, b"{}")
    assert e.value.kind == "blocked"


def test_ssrf_any_private_address_blocks(monkeypatch):
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    _fake_dns(monkeypatch, "93.184.215.14", "10.0.0.1")
    with pytest.raises(channels.ChannelError):
        channels.resolve_public("hook.example.org", 443)


def test_saas_pins_resolved_ip_no_redirects(monkeypatch):
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    _fake_dns(monkeypatch, "93.184.215.14")
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/"})
    monkeypatch.setattr(channels, "_transport", httpx.MockTransport(handler))
    with pytest.raises(channels.ChannelError) as e:
        channels._http("POST", "https://hook.example.org:8443/x", {}, b"{}")
    assert e.value.kind == "redirect" and len(seen) == 1
    (r,) = seen
    assert r.url.host == "93.184.215.14" and r.url.port == 8443
    assert r.headers["host"] == "hook.example.org:8443" and r.extensions["sni_hostname"] == "hook.example.org"
    with pytest.raises(channels.ChannelError) as e:
        channels._http("POST", "http://hook.example.org/x", {}, b"{}")
    assert e.value.kind == "blocked"


def test_form_rules_per_mode(monkeypatch):
    assert channels.check_url("http://192.168.1.10:8080/hook")        # Einzelbetrieb: alles erlaubt
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    for bad in ("http://example.org/h", "https://localhost/h", "https://127.0.0.1/h", "https://[::1]/h",
                "https://10.0.0.1/h", "https://user:pw@example.org/h"):
        with pytest.raises(ValueError):
            channels.check_url(bad)
    assert channels.check_url("https://example.org/h")


def test_single_mode_allows_private(monkeypatch):
    seen = []
    monkeypatch.setattr(channels, "_transport", httpx.MockTransport(lambda r: seen.append(r) or httpx.Response(204)))
    channels._http("POST", "http://192.168.1.10:8080/hook", {}, b"{}")
    assert seen[0].url.host == "192.168.1.10"


def test_sealed_and_not_exported(client, parent, captured):
    login(client, parent)
    _add(client, "webhook", label="Mein Hook", url="https://hook.example.org/geheim", secret="s3cret")
    with SessionLocal() as db:
        raw = db.execute(text("SELECT label, config FROM notify_channel")).one()
    assert "geheim" not in raw.config and "s3cret" not in raw.config and "Mein Hook" not in raw.label
    tok = csrf_from(client.get("/settings/konto").text)
    r = client.post("/settings/export", data={"csrf_token": tok, "current_password": PASSWORD})
    archive = zipfile.ZipFile(io.BytesIO(r.content))
    assert "notify_channel.json" not in archive.namelist()
    assert not any(b"s3cret" in archive.read(n) for n in archive.namelist())


def test_platform_and_ticket_triggers(client, parent, captured):
    login(client, parent)
    _add(client, "webhook", url="https://hook.example.org/x", group_requests="", group_alarms="")
    channels.notify_platform("backup", "/settings/konto#backup")
    from app import tickets
    tickets.notify_family(1, 42)
    events = [json.loads(r.content)["event"] for r in captured]
    assert events == ["backup", "ticket"]
    assert json.loads(captured[1].content)["url"] == "http://testserver/support/42"


def test_broken_mail_de_en():
    ctx = mailer.samples()["channel_broken"]
    de = mailer.render("channel_broken", "de", **ctx)
    en = mailer.render("channel_broken", "en", **ctx)
    assert "Benachrichtigungskanal gestört" in de.subject and "Handy" in de.text
    assert "Notification channel" in en.subject and "/settings/benachrichtigungen#kanaele" in en.html
