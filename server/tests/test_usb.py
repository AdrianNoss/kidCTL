"""USB-Datenträger: Meldung gesehener Geräte, Einstellungen, Schalter je Kind, Anfrage im Chat, Policy."""

import uuid

from sqlalchemy import select

from kidctl_common import protocol as p

from app import access, usb
from app.models import Child, MediaDevice
from conftest import SessionLocal, recv
from test_chat import connected
from test_chores import _policy


def _report(ws, *devices):
    ws.send_text(p.MediaReport(devices=list(devices)).model_dump_json())
    ws.send_text(p.Ping().model_dump_json())
    while not isinstance(recv(ws), p.Pong):
        pass


def _allowed_in_policy():
    from app import policy
    from app.models import Device
    with SessionLocal() as db:
        return policy.build_policy(db, db.scalar(select(Device.id))).usb_allowed


STICK = p.MediaDevice(serial="4C530001231108117151", kind="disk", vendor="SanDisk", model="Ultra", size_bytes=32 * 10**9)


def test_serial_normalization():
    assert p.normalize_serial(" 4c530001231108117151 ") == "4C530001231108117151"
    assert p.normalize_serial("AA12345678&0") == "AA12345678"
    assert p.normalize_serial("5&2a1b3c&0") is None                  # Windows-Ersatz-ID
    assert p.normalize_serial("0123456789ABCDEF") is None           # nicht eindeutig
    assert p.normalize_serial("000000000000") is None
    assert p.normalize_serial(None) is None
    assert access.valid_key("usb", "usb:4C530001231108117151") == "usb:4C530001231108117151"
    assert access.valid_key("usb", "usb:../x") is None and access.valid_key("usb", "exe:/x") is None


def test_report_settings_and_policy(client, parent):
    with connected(client, parent) as (ws, child_id, tok):
        with SessionLocal() as db:
            assert db.get(Child, child_id).usb_block is True          # neue Kinder gesperrt
        assert _policy(ws, child_id).usb_block is True and _allowed_in_policy() == []
        page = client.get("/settings").text
        assert 'id="datentraeger"' in page and "Noch keine Datenträger gesehen." in page
        _report(ws, STICK, p.MediaDevice(serial=None, kind="disk", vendor="NoName"))
        with SessionLocal() as db:
            rows = db.scalars(select(MediaDevice)).all()
            assert [(r.serial, r.vendor, r.allowed) for r in rows] == [("4C530001231108117151", "SanDisk", False)]
            dev_id = rows[0].id
        page = client.get("/settings").text
        assert "SanDisk Ultra" in page and "32 GB" in page
        assert client.post(f"/settings/usb/{dev_id}/allow", data={"csrf_token": tok},
                           follow_redirects=False).status_code == 303
        assert _allowed_in_policy() == ["4C530001231108117151"]
        client.post(f"/settings/usb/{dev_id}/revoke", data={"csrf_token": tok})
        assert _allowed_in_policy() == []
        assert client.post(f"/settings/usb/{dev_id}/nix", data={"csrf_token": tok}).status_code == 404
        client.post(f"/settings/usb/{dev_id}/delete", data={"csrf_token": tok})
        with SessionLocal() as db:
            assert db.scalars(select(MediaDevice)).all() == []

        page = client.get(f"/children/{child_id}/programme").text
        assert 'id="usb"' in page and "kann USB-Datenträger noch nicht sperren" in page
        assert "Programme aus dem Internet lassen sich weiter herunterladen" in page
        r = client.post(f"/children/{child_id}/usb", data={"csrf_token": tok}, follow_redirects=False)
        assert r.status_code == 303 and _policy(ws, child_id).usb_block is False


def test_request_in_chat_allows_for_family(client, parent, monkeypatch):
    with connected(client, parent) as (ws, child_id, tok):
        ws.send_text(p.AccessRequest(client_msg_id=uuid.uuid4().hex, username="max", access_kind="usb",
                                     key="usb:4C530001231108117151", name="SanDisk Ultra").model_dump_json())
        ack, msg = recv(ws), recv(ws)
        assert ack.ok and msg.access_kind == "usb" and msg.status == "pending"
        page = client.get(f"/children/{child_id}/chat").text
        assert "USB-Datenträger" in page and "Erlauben (alle Kinder)" in page and "Nur heute" not in page
        r = client.post(f"/children/{child_id}/access/{ack.message_id}", data={"csrf_token": tok, "action": "today"})
        assert r.status_code == 400                                     # „nur heute“ gibt es für Datenträger nicht
        r = client.post(f"/children/{child_id}/access/{ack.message_id}", data={"csrf_token": tok, "action": "permanent"},
                        follow_redirects=False)
        assert r.status_code == 303
        assert _allowed_in_policy() == ["4C530001231108117151"]
        with SessionLocal() as db:
            assert db.scalar(select(MediaDevice)).model == "SanDisk Ultra"
        from app.routes import pwa
        with SessionLocal() as db:   # zweite Anfrage: die Freigabe geht an alle Geräte der Familie
            from app.models import Message
            row = db.get(Message, ack.message_id)
            row.status = "pending"
            db.commit()
        pushed = []

        async def push_family(db):
            pushed.append(1)
        monkeypatch.setattr(pwa, "_push_family", push_family)
        client.post(f"/children/{child_id}/access/{ack.message_id}", data={"csrf_token": tok, "action": "permanent"})
        assert pushed == [1]
        assert "zurücknehmen unter Einstellungen → Datenträger" in client.get(f"/children/{child_id}/chat").text
        ws.send_text(p.AccessRequest(client_msg_id=uuid.uuid4().hex, username="max", access_kind="usb",
                                     key="usb:../etc", name="x").model_dump_json())
        while not isinstance(ack := recv(ws), p.Ack):   # vorher noch die Entscheidung als ChatMessage
            pass
        assert ack.error == "invalid_key"


def test_label_and_size():
    assert usb.fmt_size(32 * 10**9) == "32 GB" and usb.fmt_size(2 * 10**9) == "2.0 GB" and usb.fmt_size(0) == ""
    assert usb.label(MediaDevice(serial="X", kind="phone", vendor="", model="")) == "Handy/Kamera"
