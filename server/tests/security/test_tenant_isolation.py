"""Mandantentrennung über **alle** Routen (Teil F, wöchentlicher Tiefenscan; läuft auch in tests.yml mit).

Die Routenliste kommt aus der App selbst. Jede Route muss unten in ``ROUTES`` einer Art zugeordnet sein – eine neue
Route ohne Eintrag lässt ``test_every_route_is_classified`` fehlschlagen. Die Art wird gegen die tatsächlichen
Abhängigkeiten der Route geprüft (z. B. Eltern-Route ohne ``require_session``, Admin-Route ohne ``require_admin``).

Geprüft wird:

- Familie A (angemeldet) ruft jede Eltern-Route mit IDs aus Familie B auf → 403/404, keine Daten von B in der
  Antwort, Familie B danach unverändert (Schnappschuss aller Zeilen von B).
- Eltern-Routen ohne IDs zeigen A nie Daten von B.
- Ohne Sitzung bzw. nur mit dem Geräte-Token eines Kinderrechners: jede Eltern-Route leitet zum Login um.
- Verwaltungsbereich: Eltern-Sitzung reicht nie; Rolle *Support* bekommt auf Admin-Routen 403; fremde Passkeys
  eines anderen Betreibers bleiben unberührt.
- Geräte-Token von A: Chat-Verlauf und Aufgaben von B sind über den WebSocket nicht erreichbar.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import pyotp
import pytest
from fastapi.routing import APIRoute, APIWebSocketRoute
from sqlalchemy import text
from starlette.routing import Mount

from app import web
from app.config import Settings
from app.db import Base, engine
from app.main import app
from app.models import (
    ROLE_OWNER, Child, ChildCustomProgram, Chore, ChoreChild, DayException, Device, DeviceUser, FamilyInvite,
    Invoice, MediaDevice, Membership, Message, NotifyChannel, Operator, Parent, Passkey, Ticket, TicketMessage,
    Vacation, utcnow,
)
from app.security import hash_password, new_totp_secret, token_hash
from app.tenant import family_session
from conftest import PASSWORD, SessionLocal, add_family, csrf_from, login, platform_db, recv, two_step_login
from kidctl_common import protocol as p

PUBLIC, PARENT, OPERATOR, ADMIN, DEVICE, SIGNED = "public", "parent", "operator", "admin", "device", "signed"

# Jede Route der App: „METHODE Pfad Art“. Neue Route → hier eintragen (und ggf. Formulardaten unten ergänzen).
ROUTES_TEXT = """
GET /repo/windows/ public
GET /repo/ public
GET /healthz public
GET /login public
GET /email/verify/{token} public
GET /lang/{code} public
POST /login public
GET /login/code public
POST /login/code public
POST /login/passkey/options public
POST /login/passkey public
POST /logout parent
GET /reset public
POST /reset public
GET /reset/{token} public
POST /reset/{token} public
GET /totp-setup/{token} public
POST /totp-setup/{token} public
GET /invite/{token} public
POST /invite/{token} public
GET /admin/login public
POST /admin/login public
GET /admin/login/code public
POST /admin/login/code public
POST /admin/logout operator
POST /admin/login/passkey/options public
POST /admin/login/passkey public
GET /admin/more operator
GET /admin/info operator
GET /admin operator
GET /admin/families/{family_id} operator
POST /admin/families/{family_id}/name admin
POST /admin/families/{family_id} admin
POST /admin/support/{family_id} operator
GET /admin/support/end public
GET /admin/codes admin
POST /admin/codes admin
POST /admin/codes/{code_id}/resend admin
POST /admin/codes/{code_id}/delete admin
GET /admin/log operator
GET /admin/profile operator
POST /admin/profile operator
POST /admin/profile/password operator
POST /admin/profile/totp operator
POST /admin/profile/totp/confirm operator
POST /admin/profile/confirm operator
POST /admin/profile/confirm/passkey/options operator
POST /admin/profile/confirm/passkey operator
POST /admin/profile/passkeys/options operator
POST /admin/profile/passkeys operator
POST /admin/profile/passkeys/{passkey_id}/rename operator
POST /admin/profile/passkeys/{passkey_id}/delete operator
POST /admin/profile/sessions operator
GET /admin/tickets operator
GET /admin/tickets/{ticket_id} operator
POST /admin/tickets/{ticket_id} operator
POST /admin/tickets/{ticket_id}/status operator
GET /admin/invoices admin
GET /admin/invoices/export/{year}.csv admin
GET /admin/invoices/export/{year}.zip admin
GET /admin/invoice-settings admin
POST /admin/invoice-settings admin
POST /admin/invoice-settings/prices admin
POST /admin/families/{family_id}/invoices admin
GET /admin/invoices/{invoice_id} admin
POST /admin/invoices/{invoice_id} admin
POST /admin/invoices/{invoice_id}/delete admin
POST /admin/invoices/{invoice_id}/issue admin
POST /admin/invoices/{invoice_id}/paid admin
POST /admin/invoices/{invoice_id}/storno admin
POST /admin/invoices/{invoice_id}/resend admin
GET /admin/invoices/{invoice_id}/pdf admin
GET /admin/branding admin
POST /admin/branding admin
POST /admin/branding/provider admin
POST /admin/branding/homepage admin
GET /admin/mail-preview admin
POST /admin/mail-preview/send admin
GET /admin/newsletter admin
POST /admin/newsletter admin
GET /admin/newsletter/{newsletter_id} admin
POST /admin/newsletter/{newsletter_id} admin
POST /admin/newsletter/{newsletter_id}/send admin
POST /admin/newsletter/{newsletter_id}/delete admin
GET /signup public
POST /signup public
GET /signup/{token} public
POST /signup/{token} public
POST /api/billing/webhook signed
GET /support parent
POST /support parent
GET /support/{ticket_id} parent
POST /support/{ticket_id} parent
POST /support/{ticket_id}/close parent
GET /feature-request parent
POST /feature-request parent
GET /api/v1/lists/{list_id} device
POST /api/v1/enroll device
WS /api/v1/ws device
GET /sw.js public
GET /manifest.webmanifest public
GET /brand/icon-{size}.png public
GET /brand/logo.png public
GET /settings parent
GET /settings/{tab} parent
POST /info/seen parent
GET /settings/invoices/{invoice_id}.pdf parent
POST /settings/family parent
POST /settings/vacations parent
POST /settings/vacations/{vacation_id}/delete parent
POST /settings/holidays parent
POST /settings/newsletter parent
POST /settings/report parent
POST /settings/report/send parent
GET /settings/report/preview parent
GET /newsletter/unsubscribe/{family_id}/{sig} signed
POST /newsletter/unsubscribe/{family_id}/{sig} signed
POST /settings/billing parent
POST /settings/export parent
POST /settings/import parent
POST /settings/delete-family parent
POST /settings/support parent
POST /settings/support/revoke parent
POST /settings/backup/download parent
POST /settings/backup parent
POST /push/subscribe parent
POST /push/unsubscribe parent
POST /push/test parent
POST /settings/nintendo/start parent
POST /settings/nintendo/link parent
POST /settings/nintendo/assign parent
POST /settings/nintendo/control parent
POST /settings/nintendo/unlink parent
POST /settings/usb/{dev_id}/{action} parent
POST /settings/chores parent
POST /settings/chores/{chore_id} parent
POST /settings/chores/{chore_id}/delete parent
POST /settings/channels parent
POST /settings/channels/{channel_id} parent
POST /settings/channels/{channel_id}/delete parent
POST /settings/channels/{channel_id}/enable parent
POST /settings/channels/{channel_id}/test parent
GET /.well-known/security.txt public
GET / parent
GET /children parent
POST /children parent
POST /children/{child_id}/delete parent
GET /children/{child_id} parent
GET /children/{child_id}/zeiten parent
POST /children/{child_id}/chore-cap parent
POST /children/{child_id}/trust parent
GET /children/{child_id}/internet parent
GET /children/{child_id}/programme parent
POST /children/{child_id}/mode parent
POST /children/{child_id}/schedule parent
POST /children/{child_id}/time-bank parent
POST /children/{child_id}/limits parent
POST /children/{child_id}/limits/remove parent
POST /children/{child_id}/vacation-schedule parent
POST /children/{child_id}/credit parent
POST /family-pause parent
POST /family-pause/end parent
POST /children/{child_id}/lock parent
POST /children/{child_id}/unlock parent
POST /children/{child_id}/programs parent
POST /children/{child_id}/programs/custom parent
POST /children/{child_id}/programs/custom/{custom_id}/delete parent
GET /children/{child_id}/protokoll parent
GET /children/{child_id}/stats parent
POST /children/{child_id}/web parent
POST /children/{child_id}/exceptions/{exc_id}/delete parent
GET /children/{child_id}/chat parent
POST /children/{child_id}/chat/clear parent
GET /children/{child_id}/chat/messages parent
POST /children/{child_id}/chat parent
POST /children/{child_id}/requests/{msg_id} parent
POST /children/{child_id}/usb parent
POST /children/{child_id}/access/{msg_id} parent
POST /children/{child_id}/chores/{msg_id} parent
GET /devices parent
POST /devices/pair parent
GET /devices/{device_id} parent
POST /devices/{device_id}/update parent
POST /devices/{device_id}/mapping parent
POST /devices/{device_id}/alert parent
POST /devices/{device_id}/revoke parent
POST /devices/{device_id}/delete parent
GET /parents parent
POST /parents/invite parent
POST /parents/invites/{invite_id}/delete parent
POST /parents/{parent_id}/totp-reset parent
POST /parents/{parent_id}/delete parent
GET /profile parent
POST /profile parent
POST /profile/email/verify parent
POST /profile/password parent
POST /profile/totp parent
POST /profile/totp/confirm parent
POST /profile/confirm parent
POST /profile/confirm/passkey/options parent
POST /profile/confirm/passkey parent
POST /profile/passkeys/options parent
POST /profile/passkeys parent
POST /profile/passkeys/{passkey_id}/rename parent
POST /profile/passkeys/{passkey_id}/delete parent
"""
ROUTES = {(m, path): kind for m, path, kind in (line.split() for line in ROUTES_TEXT.strip().splitlines())}

# Pfadparameter ohne Familienbezug: feste, gültige Werte
FIXED_PARAMS = {"tab": "konto", "action": "allow", "size": "192", "token": "x" * 32, "code": "de", "year": "2026",
                "list_id": "ads", "sig": "0" * 64}

# Formulardaten, damit die Route bis zur ID-Prüfung kommt (statt 422 für fehlende Felder). Zusätzliche Felder stören
# FastAPI nicht, darum ein gemeinsamer Satz für alle Eltern-Aktionen.
FORM = {
    "name": "X", "duration": "", "extra_minutes": "30", "day": date.today().isoformat(), "weekdays_same": "1",
    "web_mode": "blacklist", "program_mode": "enforce", "body": "hallo", "hours": "5", "minutes": "30",
    "action": "approve", "decision": "approve", "approve": "1", "label": "x", "key": "exe:/x", "kind": "ntfy",
    "trust": "1", "cap": "30", "per_day": "1", "first_day": date.today().isoformat(),
    "last_day": date.today().isoformat(), "child_id": "0", "username": "x", "allowed": "1",
}

ID_PARAM = re.compile(r"\{(\w+)\}")
MARKERS = ("Fremdkind", "Geheimnis", "Fremdgerät", "fremd@example.org", "Fremdaufgabe", "Fremdticket")


def _walk(routes, prefix=""):
    """Alle Routen der App, auch die aus eingebundenen Routern (FastAPI ≥ 0.165: ``_IncludedRouter``)."""
    for r in routes:
        if hasattr(r, "original_router"):
            yield from _walk(r.original_router.routes, prefix + (r.include_context.prefix or ""))
        elif isinstance(r, Mount):
            continue   # /static, /repo: statische Dateien ohne Familienbezug
        else:
            yield prefix, r


def app_routes() -> dict[tuple[str, str], object]:
    out = {}
    for prefix, r in _walk(app.routes):
        path = prefix + r.path
        if isinstance(r, APIWebSocketRoute):
            out[("WS", path)] = r
        elif isinstance(r, APIRoute):
            for m in r.methods - {"HEAD"}:
                out[(m, path)] = r
    return out


def _deps(dependant, acc=None) -> set[str]:
    acc = set() if acc is None else acc
    for d in dependant.dependencies:
        if d.call is not None:
            acc.add(getattr(d.call, "__name__", ""))
        _deps(d, acc)
    return acc


# ---------- Klassifizierung ----------

def test_every_route_is_classified():
    actual = set(app_routes())
    missing = sorted(actual - set(ROUTES))
    stale = sorted(set(ROUTES) - actual)
    assert not missing, f"Route(n) ohne Mandanten-Einordnung – in ROUTES_TEXT eintragen: {missing}"
    assert not stale, f"Einträge ohne Route – aus ROUTES_TEXT entfernen: {stale}"


def test_classification_matches_dependencies():
    wrong = []
    for key, route in app_routes().items():
        kind, deps = ROUTES[key], _deps(route.dependant)
        parent = "require_session" in deps
        operator = "require_operator" in deps
        admin = bool({"require_admin", "admin_csrf"} & deps)
        ok = {
            PARENT: parent and not operator,
            OPERATOR: operator and not admin and not parent,
            ADMIN: admin,
            PUBLIC: not (parent or operator),
            SIGNED: not (parent or operator),
            DEVICE: not (parent or operator),
        }[kind]
        if key[0] == "POST" and kind == PARENT and "csrf_protect" not in deps:
            ok = False
        if key[0] == "POST" and kind in (OPERATOR, ADMIN) and key[1] != "/admin/logout" \
                and "operator_csrf" not in deps:
            ok = False
        if not ok:
            wrong.append((key, kind, sorted(deps)))
    assert not wrong, f"Abhängigkeiten passen nicht zur Einordnung (Prüfung fehlt?): {wrong}"


# ---------- Testdaten ----------

@pytest.fixture
def features(monkeypatch):
    """Optionale Bereiche an (SaaS-Tickets, Feature-Vorschläge; Nintendo ist im Testmodus an), damit sie mitgeprüft
    werden."""
    monkeypatch.setattr(Settings, "saas", property(lambda s: True))
    monkeypatch.setattr(Settings, "feature_requests", property(lambda s: True))
    monkeypatch.setitem(web.templates.env.globals, "SAAS", True)


DEVICE_A_TOKEN = "a" * 43
DEVICE_B_TOKEN = "b" * 43


@pytest.fixture
def world(client, parent, features):
    """Familie A (Testfamilie 1, Eltern „mama“, ein Kind, ein Gerät) und Familie B mit je einem Objekt jeder Art."""
    with SessionLocal() as db:
        a_child = Child(name="Eigenkind")
        a_dev = Device(name="Eigengerät", token_hash=token_hash(DEVICE_A_TOKEN))
        db.add_all([a_child, a_dev])
        db.flush()
        db.add(DeviceUser(device_id=a_dev.id, username="ak", uid=1000, child_id=a_child.id))
        db.commit()
        a = {"child": a_child.id, "device": a_dev.id}

    fid = add_family("Fremdfamilie")
    with family_session(fid) as db:
        bp = Parent(username="fremd", email="fremd@example.org", password_hash=hash_password(PASSWORD),
                    totp_secret=new_totp_secret())
        db.add(bp)
        db.flush()
        db.add(Membership(parent_id=bp.id, role=ROLE_OWNER))
        child = Child(name="Fremdkind")
        dev = Device(name="Fremdgerät", token_hash=token_hash(DEVICE_B_TOKEN))
        db.add_all([child, dev])
        db.flush()
        chore = Chore(name="Fremdaufgabe", minutes=15)
        msg = Message(child_id=child.id, from_child=True, body="Geheimnis", kind="extension_request",
                      status="pending", requested_minutes=10, request_day=date.today(), device_id=dev.id)
        ticket = Ticket(subject="Fremdticket", category="tech", created_by=bp.id)
        objs = dict(
            invite=FamilyInvite(token_hash="c" * 64, email="einladung@example.org", created_by=bp.id,
                                expires_at=utcnow() + timedelta(days=3)),
            exc=DayException(child_id=child.id, day=date.today() + timedelta(days=1), extra_minutes=30),
            custom=ChildCustomProgram(child_id=child.id, key="exe:/fremd", name="Fremdprogramm"),
            vacation=Vacation(name="Fremdferien", first_day=date.today(), last_day=date.today()),
            channel=NotifyChannel(parent_id=bp.id, kind="ntfy", label="Fremdkanal", config="{}"),
            media=MediaDevice(serial="FREMD-1", model="Fremdstick", last_device_id=dev.id),
            chore=chore, msg=msg, ticket=ticket,
        )
        db.add_all([DeviceUser(device_id=dev.id, username="fk", uid=1001, child_id=child.id), *objs.values()])
        db.flush()
        db.add_all([ChoreChild(chore_id=chore.id, child_id=child.id),
                    TicketMessage(ticket_id=ticket.id, body="Geheimnis", parent_id=bp.id)])
        db.commit()
        b = {k: o.id for k, o in objs.items()}
        b.update(family=fid, parent=bp.id, child=child.id, device=dev.id)
    with platform_db() as db:
        pk = Passkey(kind="parent", account_id=b["parent"], credential_id="fremd-cred", public_key=b"x",
                     name="Fremdschlüssel")
        inv = Invoice(family_id=fid, status="open", number="RE-2026-9999", family_label="Fremdkind", pdf="")
        db.add_all([pk, inv])
        db.commit()
        b.update(passkey=pk.id, invoice=inv.id)
    return {"a": a, "b": b}


B_PARAM = {"child_id": "child", "device_id": "device", "parent_id": "parent", "invite_id": "invite",
           "exc_id": "exc", "custom_id": "custom", "msg_id": "msg", "vacation_id": "vacation", "chore_id": "chore",
           "channel_id": "channel", "dev_id": "media", "passkey_id": "passkey", "invoice_id": "invoice",
           "ticket_id": "ticket", "family_id": "family"}


def snapshot(family_id: int, parent_id: int) -> dict:
    """Alle Zeilen der Familie B (jede Tabelle mit ``family_id``) plus Account, Passkeys und Rechnungen – roh per SQL,
    also verschlüsselt wie gespeichert (ohne Familienschlüssel)."""
    where = {"parent": "id = :p", "passkey": "account_id = :p", "family": "id = :f"}
    out = {}
    with engine.connect() as conn:
        for table in Base.metadata.sorted_tables:
            cond = "family_id = :f" if "family_id" in table.c else where.get(table.name)
            if cond is None:
                continue
            order = ", ".join(c.name for c in table.primary_key.columns)
            rows = conn.execute(text(f'SELECT * FROM "{table.name}" WHERE {cond} ORDER BY {order}'),
                                {"f": family_id, "p": parent_id}).all()
            out[table.name] = [tuple(r) for r in rows]
    return out


def _fill(path: str, ids: dict) -> str:
    def sub(m):
        name = m.group(1)
        if name in B_PARAM:
            return str(ids[B_PARAM[name]])
        return FIXED_PARAMS[name]
    return ID_PARAM.sub(sub, path)


def _request(client, method, path, tok, **kw):
    if method == "GET":
        return client.get(path, follow_redirects=False, **kw)
    return client.post(path, data={"csrf_token": tok, **FORM}, follow_redirects=False, **kw)


# ---------- Eltern-Routen ----------

def test_parent_routes_reject_foreign_ids(client, parent, world):
    """Familie A mit eigener Sitzung gegen jede Eltern-Route mit IDs aus Familie B."""
    b = world["b"]
    before = snapshot(b["family"], b["parent"])
    login(client, parent)
    tok = csrf_from(client.get("/children").text)
    bad = []
    for (method, path), kind in sorted(ROUTES.items()):
        if kind != PARENT or not (set(ID_PARAM.findall(path)) & set(B_PARAM)):
            continue
        url = _fill(path, b)
        r = _request(client, method, url, tok)
        leaked = [m for m in MARKERS if m in r.text]
        if r.status_code not in (403, 404) or leaked:
            bad.append((method, url, r.status_code, leaked))
    assert not bad, f"Fremde IDs nicht abgewiesen: {bad}"
    # Gegenprobe: dieselben Seiten mit eigenen IDs gehen (sonst wäre das 404 oben nichtssagend)
    a = world["a"]
    for url in (f"/children/{a['child']}", f"/children/{a['child']}/chat", f"/devices/{a['device']}"):
        assert client.get(url).status_code == 200, url
    assert snapshot(b["family"], b["parent"]) == before, "Daten von Familie B wurden verändert"


def test_parent_pages_without_ids_show_only_own_family(client, parent, world):
    login(client, parent)
    bad = []
    for (method, path), kind in sorted(ROUTES.items()):
        if kind != PARENT or method != "GET" or set(ID_PARAM.findall(path)) & set(B_PARAM):
            continue
        r = client.get(_fill(path, world["b"]), follow_redirects=False)
        leaked = [m for m in MARKERS if m in r.text]
        if leaked:
            bad.append((path, leaked))
    for tab in ("familie", "benachrichtigungen", "konto", "info"):
        leaked = [m for m in MARKERS if m in client.get(f"/settings/{tab}").text]
        if leaked:
            bad.append((tab, leaked))
    assert not bad, f"Daten von Familie B sichtbar: {bad}"


@pytest.mark.parametrize("auth", ["none", "device-bearer", "device-cookie"])
def test_parent_routes_need_parent_session(client, world, auth):
    """Ohne Sitzung bzw. mit dem Geräte-Token des Kinderrechners: jede Eltern-Route → Login."""
    headers, cookies = {}, {}
    if auth == "device-bearer":
        headers["Authorization"] = f"Bearer {DEVICE_A_TOKEN}"
    elif auth == "device-cookie":
        cookies["kidctl_session"] = DEVICE_A_TOKEN
    client.cookies.clear()
    for k, v in cookies.items():
        client.cookies.set(k, v)
    bad = []
    for (method, path), kind in sorted(ROUTES.items()):
        if kind != PARENT:
            continue
        url = _fill(path, {**world["b"], **world["a"]})
        r = _request(client, method, url, "x", headers=headers)
        if not (r.status_code == 303 and r.headers["location"] == "/login") and r.status_code not in (401, 403):
            bad.append((method, url, r.status_code))
    assert not bad, f"Eltern-Route ohne Eltern-Sitzung erreichbar: {bad}"


def test_signed_routes_reject_foreign_family_without_signature(client, world):
    b = world["b"]
    before = snapshot(b["family"], b["parent"])
    for method in ("GET", "POST"):
        r = _request(client, method, f"/newsletter/unsubscribe/{b['family']}/{'0' * 64}", "x")
        assert r.status_code in (400, 403, 404), (method, r.status_code)
    r = client.post("/api/billing/webhook", json={"family_id": b["family"], "status": "canceled"})
    assert r.status_code in (400, 401, 403, 404), r.status_code
    assert snapshot(b["family"], b["parent"]) == before


# ---------- Verwaltungsbereich ----------

def _operator(role: str, name: str) -> Operator:
    with platform_db() as db:
        op = Operator(username=name, password_hash=hash_password(PASSWORD), totp_secret=new_totp_secret(), role=role)
        db.add(op)
        db.commit()
        return op


def _operator_login(client, op):
    r = two_step_login(client, "/admin/login", op.username, PASSWORD, pyotp.TOTP(op.totp_secret).now())
    assert r.status_code == 303


def test_admin_area_needs_operator_session(client, parent, world):
    """Eltern-Sitzung (Familie A) und ohne Anmeldung: Verwaltungsbereich nie erreichbar."""
    ids = {**world["b"], "code_id": 1, "newsletter_id": 1}
    for logged_in in (False, True):
        if logged_in:
            login(client, parent)
        tok = csrf_from(client.get("/children").text) if logged_in else "x"
        bad = []
        for (method, path), kind in sorted(ROUTES.items()):
            if kind not in (OPERATOR, ADMIN):
                continue
            url = ID_PARAM.sub(lambda m: str(ids.get(m.group(1), ids.get(B_PARAM.get(m.group(1)), 1)))
                               if m.group(1) != "year" else "2026", path)
            r = _request(client, method, url, tok)
            if not (r.status_code == 303 and r.headers["location"] == "/admin/login") \
                    and r.status_code not in (401, 403, 404):
                bad.append((logged_in, method, url, r.status_code))
        assert not bad, f"Verwaltungsbereich ohne Betreiber-Sitzung erreichbar: {bad}"


def test_support_role_gets_403_on_admin_routes(client, world):
    support = _operator("support", "op-support")
    _operator_login(client, support)
    tok = csrf_from(client.get("/admin/profile").text)
    bad = []
    for (method, path), kind in sorted(ROUTES.items()):
        if kind != ADMIN:
            continue
        url = ID_PARAM.sub(lambda m: "2026" if m.group(1) == "year" else str(world["b"]["family"]), path)
        if method == "GET":
            r = client.get(url, follow_redirects=False)
        else:
            r = client.post(url, data={"csrf_token": tok}, follow_redirects=False)
        if r.status_code != 403:
            bad.append((method, url, r.status_code))
    assert not bad, f"Rolle Support erreicht Admin-Routen: {bad}"


def test_operator_cannot_touch_other_operators_passkey(client, world):
    admin = _operator("admin", "op-admin")
    with platform_db() as db:
        pk = Passkey(kind="operator", account_id=admin.id, credential_id="admin-cred", public_key=b"x", name="Adm")
        db.add(pk)
        db.commit()
        pk_id = pk.id
    support = _operator("support", "op-support")
    _operator_login(client, support)
    tok = csrf_from(client.get("/admin/profile").text)
    for action in ("rename", "delete"):
        r = client.post(f"/admin/profile/passkeys/{pk_id}/{action}", data={"csrf_token": tok, "name": "weg"},
                        follow_redirects=False)
        assert r.status_code in (403, 404), (action, r.status_code)
    with platform_db() as db:
        pk = db.get(Passkey, pk_id)
        assert pk is not None and pk.name == "Adm"


# ---------- Geräte-Token ----------

def test_device_token_cannot_reach_other_family(client, world):
    b = world["b"]
    before = snapshot(b["family"], b["parent"])
    with client.websocket_connect(p.WS_PATH, headers={"Authorization": f"Bearer {DEVICE_A_TOKEN}"}) as ws:
        ws.send_text(p.Hello(protocol_version=1, agent_version="0.52.0", hostname="pc").model_dump_json())
        assert isinstance(recv(ws), p.Welcome)
        # Aufgabe von B als erledigt melden – auch mit dem Benutzernamen des fremden Kindes
        for user in ("ak", "fk"):
            ws.send_text(p.ChoreDone(client_msg_id=f"chore-{user}-0001", username=user, chore_id=b["chore"],
                                     day=date.today()).model_dump_json())
            ack = recv(ws)
            assert isinstance(ack, p.Ack) and not ack.ok, (user, ack)
        # Chat-Verlauf: nie Nachrichten von B
        for user in ("ak", "fk"):
            ws.send_text(p.ChatSync(username=user, after_id=0).model_dump_json())
        ws.send_text(p.Ping().model_dump_json())
        while not isinstance(msg := recv(ws), p.Pong):
            assert "Geheimnis" not in msg.model_dump_json(), msg
    assert snapshot(b["family"], b["parent"]) == before


def test_device_token_of_other_family_does_not_open_lists_of_b(client, world):
    """Blocklisten sind familienübergreifend; nur gültige Geräte-Token bekommen sie (kein Familienbezug)."""
    r = client.get(p.LISTS_PATH + "/ads", headers={"Authorization": "Bearer ungueltig"})
    assert r.status_code in (401, 403, 404)


def test_database_has_no_unfiltered_family_tables():
    """Jede Tabelle mit ``family_id`` gehört zu einem familienbezogenen Modell (sonst greift der Filter nicht)."""
    from app.models import FamilyScoped
    scoped = {m.class_.__table__.name for m in Base.registry.mappers if issubclass(m.class_, FamilyScoped)}
    allowed_platform = {"invoice", "admin_log", "support_session", "signup_code", "family"}
    unscoped = sorted(t.name for t in Base.metadata.sorted_tables
                      if "family_id" in t.c and t.name not in scoped and t.name not in allowed_platform)
    assert not unscoped, f"Tabellen mit family_id ohne FamilyScoped: {unscoped}"
