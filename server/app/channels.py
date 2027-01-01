"""Weitere Benachrichtigungskanäle der Eltern: ntfy, Matrix, Webhook (spec.md „Benachrichtigungskanäle“).

Die Kanäle laufen über fremde Server und tragen deshalb nur die Art des Ereignisses ohne Namen plus einen absoluten
Link – nie Kind, Gerät, Programm, Website oder Chat-Text. Web Push (``app.push``) bleibt davon unberührt; die Auslöser
rufen zusätzlich :func:`notify` auf.

- Versand im Hintergrund (eigener Thread-Pool), ein Wiederholungsversuch nach 30 s.
- Je Kanal „zuletzt erfolgreich“ bzw. letzter Fehler (nur Fehlerart). 24 h ohne Erfolg trotz Versuchen → „gestört“:
  pausiert, eine Hinweis-Mail und Web Push an das Elternteil.
- Drosselung: höchstens 30 Nachrichten je Kanal und Stunde, Rest verworfen und einmal geloggt.
- SaaS: nur ``https`` und öffentliche Ziele; Prüfung nach DNS-Auflösung bei jedem Versand, Verbindung zur geprüften
  Adresse (kein zweites Auflösen), keine Weiterleitungen, kurze Timeouts. Einzelbetrieb: alles erlaubt.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import logging
import re
import secrets
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, timezone
from html import escape
from urllib.parse import quote

import httpx
from sqlalchemy import select

from . import branding, i18n
from .config import settings
from .i18n import N_, _
from .models import NotifyChannel, Parent, utcnow
from .tenant import family_ids, family_session, platform_session

log = logging.getLogger("kidctl.channels")

KINDS = {"ntfy": "ntfy", "matrix": "Matrix", "webhook": "Webhook"}
GROUPS = {"requests": N_("Anfragen und Nachrichten"), "alarms": N_("Alarme"), "account": N_("Konto und Betrieb")}
GROUP_HINTS = {"requests": N_("Chat, Verlängerung, Freigabe, Aufgabe erledigt"),
               "alarms": N_("Integritätsfehler, Gerät offline, Agent-Update, Vertrauensmodus"),
               "account": N_("Abo, Support-Tickets, Betriebshinweise")}
# Ereignis -> (Gruppe, Text ohne Namen). Gruppe None: immer (Testnachricht)
EVENTS = {
    "message": ("requests", N_("neue Nachricht")),
    "extension_request": ("requests", N_("neue Verlängerungsanfrage")),
    "access_request": ("requests", N_("neue Freigabe-Anfrage")),
    "chore_done": ("requests", N_("Aufgabe erledigt")),
    "integrity": ("alarms", N_("Integritätsfehler auf einem Gerät")),
    "offline": ("alarms", N_("Gerät offline")),
    "update": ("alarms", N_("Agent-Update auf einem Gerät nötig")),
    "trust": ("alarms", N_("Vertrauensmodus: Limit überschritten")),
    "billing": ("account", N_("Hinweis zum Abo")),
    "ticket": ("account", N_("Neuigkeit zu einem Support-Ticket")),
    "backup": ("account", N_("Hinweis zum Datenbank-Backup")),
    "test": (None, N_("Testnachricht – der Kanal funktioniert.")),
}
NTFY_TAGS = {"requests": "speech_balloon", "alarms": "warning", "account": "information_source", None: "white_check_mark"}
ERRORS = {"timeout": N_("Zeitüberschreitung"), "network": N_("Verbindung fehlgeschlagen"),
          "dns": N_("Name nicht auflösbar"), "blocked": N_("Ziel nicht erlaubt (nur öffentliche https-Adressen)"),
          "redirect": N_("Weiterleitung (nicht erlaubt)"), "config": N_("Einstellungen unvollständig")}

MAX_PER_PARENT = 5
RATE_LIMIT = 30              # Nachrichten je Kanal und Stunde
RETRY_DELAY = 30.0           # Sekunden bis zum Wiederholungsversuch
BROKEN_AFTER = timedelta(hours=24)
TIMEOUT = httpx.Timeout(10.0, connect=5.0)
DEFAULT_NTFY = "https://ntfy.sh"
TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ROOM_RE = re.compile(r"^![^:\s]+:[^\s]+$")


class ChannelError(Exception):
    """Zustellung fehlgeschlagen; ``kind`` ist die Fehlerart (keine Antworttexte)."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def error_label(kind: str) -> str:
    if kind.startswith("http_"):
        return f"HTTP {kind[5:]}"
    return _(ERRORS[kind]) if kind in ERRORS else kind


def groups_of(ch: NotifyChannel) -> set[str]:
    return {g for g in (ch.groups or "").split(",") if g in GROUPS}


# ---------- Ziele prüfen (SSRF-Schutz im SaaS-Modus) ----------

def _public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local
                                 or ip.is_private or ip.is_unspecified)


def resolve_public(host: str, port: int) -> str:
    """Alle Adressen von ``host`` müssen öffentlich sein; gibt die erste zurück (Verbindung genau dorthin)."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as e:
        raise ChannelError("dns") from e
    addrs = []
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not _public(ip):
            raise ChannelError("blocked")
        addrs.append(str(ip))
    if not addrs:
        raise ChannelError("dns")
    return addrs[0]


def check_url(value: str) -> str:
    """Formularprüfung einer Adresse; gibt sie bereinigt zurück oder wirft ``ValueError`` (übersetzter Text)."""
    value = (value or "").strip()
    try:
        url = httpx.URL(value)
    except Exception:
        raise ValueError(_("Ungültige Adresse.")) from None
    if len(value) > 512 or url.scheme not in ("http", "https") or not url.host or url.userinfo:
        raise ValueError(_("Ungültige Adresse."))
    if settings.saas:
        if url.scheme != "https":
            raise ValueError(_("Nur https-Adressen sind erlaubt."))
        host = url.host.lower()
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")) or \
                (literal is not None and not _public(literal)):
            raise ValueError(_("Nur öffentliche Adressen sind erlaubt."))
    return value


# ---------- HTTP ----------

_transport: httpx.BaseTransport | None = None   # Tests: httpx.MockTransport


def request(method: str, url: str, headers: dict, body: bytes) -> httpx.Response:
    """Anfrage an eine von Eltern angegebene Adresse (Kanäle, Web Push): Zielprüfung im SaaS, keine Weiterleitungen."""
    target = httpx.URL(url)
    extensions = {}
    if settings.saas:
        if target.scheme != "https":
            raise ChannelError("blocked")
        ip = resolve_public(target.host, target.port or 443)
        headers = {**headers, "Host": target.netloc.decode("ascii")}
        extensions["sni_hostname"] = target.host     # TLS prüft das Zertifikat gegen den Namen, nicht die IP
        target = target.copy_with(host=ip)
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False, trust_env=not settings.saas,
                          transport=_transport) as client:
            return client.request(method, target, headers=headers, content=body, extensions=extensions)
    except httpx.TimeoutException as e:
        raise ChannelError("timeout") from e
    except httpx.HTTPError as e:
        raise ChannelError("network") from e


def _http(method: str, url: str, headers: dict, body: bytes) -> None:
    r = request(method, url, headers, body)
    if 300 <= r.status_code < 400:
        raise ChannelError("redirect")
    if r.status_code >= 400:
        raise ChannelError(f"http_{r.status_code}")


def build(kind: str, cfg: dict, event: str, url: str, now=None) -> tuple[str, str, dict, bytes]:
    """(Methode, Adresse, Header, Body) einer Nachricht. Texte in der aktuellen Sprache (``i18n.use``)."""
    group, text = EVENTS[event]
    name = branding.name()
    title = f"{name}: {_(text)}"
    now = now or utcnow()
    if kind == "ntfy":
        server = (cfg.get("server") or DEFAULT_NTFY).rstrip("/")
        headers = {"Content-Type": "application/json"}
        if cfg.get("token"):
            headers["Authorization"] = f"Bearer {cfg['token']}"
        body = {"topic": cfg.get("topic", ""), "title": name, "message": _(text), "click": url,
                "tags": [NTFY_TAGS[group]]}
        return "POST", server + "/", headers, json.dumps(body, ensure_ascii=False).encode()
    if kind == "matrix":
        hs = (cfg.get("homeserver") or "").rstrip("/")
        path = (f"/_matrix/client/v3/rooms/{quote(cfg.get('room', ''), safe='')}/send/m.room.message/"
                f"kidctl-{secrets.token_hex(12)}")
        body = {"msgtype": "m.notice", "body": f"{title}\n{url}", "format": "org.matrix.custom.html",
                "formatted_body": f'{escape(title)}<br><a href="{escape(url)}">{escape(url)}</a>'}
        return ("PUT", hs + path, {"Authorization": f"Bearer {cfg.get('token', '')}",
                                   "Content-Type": "application/json"},
                json.dumps(body, ensure_ascii=False).encode())
    if kind == "webhook":
        body = json.dumps({"event": event, "group": group or "", "title": title, "url": url,
                           "time": now.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")},
                          ensure_ascii=False).encode()
        headers = {"Content-Type": "application/json", "User-Agent": "kidCTL-Webhook", "X-KidCTL-Event": event}
        if cfg.get("secret"):
            ts = str(int(now.replace(tzinfo=timezone.utc).timestamp()))
            headers["X-KidCTL-Timestamp"] = ts
            headers["X-KidCTL-Signature"] = "sha256=" + sign(cfg["secret"], ts, body)
        return "POST", cfg.get("url", ""), headers, body
    raise ChannelError("config")


def sign(secret: str, timestamp: str, body: bytes) -> str:
    """HMAC-SHA256 (hex) über ``<Zeitstempel>.<Body>``."""
    return hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


# ---------- Drosselung ----------

_lock = threading.Lock()
_sent: dict[int, list[float]] = {}
_throttled: set[int] = set()


def _allow(channel_id: int) -> bool:
    now = time.monotonic()
    with _lock:
        times = [t for t in _sent.get(channel_id, []) if now - t < 3600]
        if len(times) >= RATE_LIMIT:
            _sent[channel_id] = times
            if channel_id not in _throttled:
                _throttled.add(channel_id)
                log.warning("Kanal %s gedrosselt: mehr als %d Nachrichten je Stunde, weitere werden verworfen",
                            channel_id, RATE_LIMIT)
            return False
        times.append(now)
        _sent[channel_id] = times
        _throttled.discard(channel_id)
        return True


# ---------- Versand ----------

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="kidctl-channels")


def _submit(fn, *args) -> None:
    """Im Hintergrund ausführen (Tests ersetzen das durch einen direkten Aufruf)."""
    _executor.submit(_safe, fn, *args)


def _later(delay: float, fn, *args) -> None:
    t = threading.Timer(delay, _submit, args=(fn, *args))
    t.daemon = True
    t.start()


def _safe(fn, *args) -> None:
    try:
        fn(*args)
    except Exception:
        log.exception("Benachrichtigungskanal: Versand fehlgeschlagen")


def notify(family_id: int, event: str, path: str) -> None:
    """Ereignis an alle passenden Kanäle der Eltern von ``family_id`` (nicht blockierend). ``path`` relativ zu
    ``BASE_URL``, ohne Namen."""
    if not settings.channels or event not in EVENTS:
        return
    _submit(_dispatch, family_id, event, path)


def notify_platform(event: str, path: str) -> None:
    """Betriebshinweis (Backup): wie ``push.send_platform_alert`` nur im Einzelbetrieb an die einzige Familie."""
    if not settings.channels:
        return
    with platform_session() as db:
        families = family_ids(db)
    if len(families) == 1:
        notify(families[0], event, path)


def _dispatch(family_id: int, event: str, path: str) -> None:
    group = EVENTS[event][0]
    with family_session(family_id) as db:
        ids = [ch.id for ch in db.scalars(select(NotifyChannel).where(NotifyChannel.disabled_at.is_(None))
                                          .order_by(NotifyChannel.id))
               if group in groups_of(ch)]
    for cid in ids:
        if _allow(cid):
            _submit(_attempt, family_id, cid, event, path, True)


def _prepare(db, ch: NotifyChannel, event: str, path: str):
    parent = db.get(Parent, ch.parent_id)
    try:
        cfg = json.loads(ch.config or "{}")
    except ValueError:
        cfg = {}
    with i18n.use(i18n.parent_language(parent) if parent else "de"):
        return build(ch.kind, cfg, event, settings.base_url.rstrip("/") + path)


def _attempt(family_id: int, channel_id: int, event: str, path: str, retry: bool) -> None:
    with family_session(family_id) as db:
        ch = db.get(NotifyChannel, channel_id)
        if ch is None or ch.disabled_at is not None:
            return
        request = _prepare(db, ch, event, path)
    try:
        _http(*request)
    except ChannelError as e:
        if retry:
            log.info("Kanal %s: Zustellung fehlgeschlagen (%s), neuer Versuch in %d s", channel_id, e.kind,
                     RETRY_DELAY)
            _later(RETRY_DELAY, _attempt, family_id, channel_id, event, path, False)
            return
        _record(family_id, channel_id, e.kind)
        return
    _record(family_id, channel_id, None)


def _record(family_id: int, channel_id: int, error: str | None) -> None:
    """Ergebnis speichern; nach 24 h ohne Erfolg als „gestört“ pausieren und das Elternteil benachrichtigen."""
    broken = None
    with family_session(family_id) as db:
        ch = db.get(NotifyChannel, channel_id)
        if ch is None:
            return
        now = utcnow()
        if error is None:
            ch.last_ok_at, ch.failing_since = now, None
        else:
            ch.last_error, ch.last_error_at = error, now
            ch.failing_since = ch.failing_since or now
            log.warning("Kanal %s (%s): Zustellung fehlgeschlagen (%s)", ch.id, ch.kind, error)
            if ch.disabled_at is None and now - ch.failing_since >= BROKEN_AFTER:
                ch.disabled_at = now
                broken = (ch.parent_id, ch.kind, ch.label)
                log.warning("Kanal %s (%s) seit 24 h gestört – pausiert", ch.id, ch.kind)
        db.commit()
    if broken:
        _broken_notice(family_id, *broken)


def _broken_notice(family_id: int, parent_id: int, kind: str, label: str) -> None:
    from . import accounts, mailer, push
    link = f"{settings.base_url.rstrip('/')}/settings/benachrichtigungen#kanaele"
    with family_session(family_id) as db:
        parent = db.get(Parent, parent_id)
        if parent is None:
            return
        lang = i18n.parent_language(parent)
        if settings.mail_enabled and accounts.email_usable(parent):
            try:
                mailer.send(parent.email, "channel_broken", lang, name=parent.display_name or parent.username,
                            kind=KINDS.get(kind, kind), label=label, link=link)
            except Exception:
                log.exception("Hinweis-Mail zu gestörtem Kanal fehlgeschlagen")
    try:
        push.send_to_parents_sync(lambda: _("Benachrichtigungskanal gestört"),
                                  lambda: _("Ein Kanal ({kind}) ist seit 24 Stunden nicht erreichbar und pausiert.")
                                  .format(kind=KINDS.get(kind, kind)),
                                  "/settings/benachrichtigungen#kanaele", tag="channel-broken",
                                  parent_id=parent_id, family_id=family_id)
    except Exception:
        log.exception("Push zu gestörtem Kanal fehlgeschlagen")


def send_test(db, ch: NotifyChannel) -> str | None:
    """Testnachricht sofort (ohne Wiederholung); ``None`` = zugestellt, sonst Fehlerart. Speichert den Status."""
    if not _allow(ch.id):
        return "throttled"
    try:
        _http(*_prepare(db, ch, "test", "/settings/benachrichtigungen"))
    except ChannelError as e:
        ch.last_error, ch.last_error_at = e.kind, utcnow()
        return e.kind
    ch.last_ok_at, ch.failing_since = utcnow(), None
    return None


def reactivate(ch: NotifyChannel) -> None:
    ch.disabled_at = ch.failing_since = None
    ch.last_error, ch.last_error_at = "", None


# ---------- Formular ----------

def parse_form(kind: str, form: dict, old: dict | None = None) -> tuple[dict, str]:
    """Formular -> (Konfiguration, Gruppen). Leere Geheimnisfelder behalten den alten Wert. ``ValueError`` mit
    übersetztem Text bei falschen Angaben."""
    old = old or {}
    clear = bool(form.get("clear_secret"))
    if kind == "ntfy":
        topic = (form.get("topic") or "").strip()
        if not TOPIC_RE.match(topic):
            raise ValueError(_("Topic: 1–64 Zeichen, nur Buchstaben, Ziffern, - und _."))
        token = (form.get("token") or "").strip() or ("" if clear else old.get("token", ""))
        cfg = {"server": check_url(form.get("server") or DEFAULT_NTFY), "topic": topic, "token": token}
    elif kind == "matrix":
        room = (form.get("room") or "").strip()
        if not ROOM_RE.match(room):
            raise ValueError(_("Raum-ID im Format !abc123:example.org angeben (Raumeinstellungen → Erweitert)."))
        token = (form.get("token") or "").strip() or old.get("token", "")
        if not token:
            raise ValueError(_("Access-Token des Bot-Kontos fehlt."))
        cfg = {"homeserver": check_url(form.get("homeserver") or ""), "room": room, "token": token}
    elif kind == "webhook":
        secret = (form.get("secret") or "").strip() or ("" if clear else old.get("secret", ""))
        cfg = {"url": check_url(form.get("url") or ""), "secret": secret}
    else:
        raise ValueError(_("Unbekannter Kanaltyp."))
    if any(len(v) > 512 for v in cfg.values()):
        raise ValueError(_("Angabe zu lang."))
    groups = [g for g in GROUPS if form.get(f"group_{g}")]
    if not groups:
        raise ValueError(_("Mindestens eine Ereignisgruppe wählen."))
    return cfg, ",".join(groups)
