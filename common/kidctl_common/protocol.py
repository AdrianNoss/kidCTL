"""WebSocket-Protokoll Agent <-> Server.

Jede Nachricht ist ein JSON-Objekt mit Feld ``type``. Der Agent sendet als erste Nachricht
``hello`` mit seiner Protokollversion; der Server antwortet mit ``welcome`` oder ``error``.

Versionierung: ``PROTOCOL_VERSION`` ist die aktuelle Version. Der Server akzeptiert alle
Versionen in ``SUPPORTED_VERSIONS`` (Ziel: aktuelle + mindestens eine ältere).
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

# Strenge Formate für Werte, die der Agent in Dateien, Pfade oder PAM-Listen schreibt – ein
# fehlerhafter oder kompromittierter Server darf darüber nichts außerhalb der Policy bewirken
# (z. B. Zeilenumbruch im Benutzernamen -> weitere Einträge in der PAM-Sperrliste).
USERNAME_PATTERN = r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,31}\$?$"
UserName = Annotated[str, StringConstraints(pattern=USERNAME_PATTERN)]
# Kind-IDs bestimmen den Resolver-Port (5300 + ID) -> nach oben begrenzt
ChildId = Annotated[int, Field(ge=1, le=2**31 - 1)]

# Version 2 (2026-11-23): Sperrzeiten (``DayRule.blocks``) und Zeitfenster über Mitternacht (Ende < Beginn).
# Geräte mit Version 1 erhalten eine abgespeckte Policy (``downgrade_policy``).
# Version 3 (2026-12-05): ``UsageUpdate.switch_seconds`` (Nintendo-Switch-Anteil an ``others_seconds``, nur Anzeige);
# ältere Agenten ignorieren das Feld und rechnen die Switch-Zeit über ``others_seconds`` trotzdem an.
PROTOCOL_VERSION = 3
SUPPORTED_VERSIONS = frozenset({1, 2, 3})

WS_PATH = "/api/v1/ws"
ENROLL_PATH = "/api/v1/enroll"
LISTS_PATH = "/api/v1/lists"  # GET {LISTS_PATH}/<id>, Authorization: Bearer <Geräte-Token>

# WebSocket-Close-Codes (4000–4999 anwendungsspezifisch)
CLOSE_UNAUTHORIZED = 4401
CLOSE_REVOKED = 4403
CLOSE_UNSUPPORTED_VERSION = 4426
CLOSE_PROTOCOL_ERROR = 4400
CLOSE_REPLACED = 4409


# ---------- Kopplung (HTTP) ----------

class EnrollRequest(BaseModel):
    code: str = Field(min_length=8, max_length=16)
    hostname: str = Field(min_length=1, max_length=255)


class EnrollResponse(BaseModel):
    device_id: int
    token: str
    protocol_version: int = PROTOCOL_VERSION


# ---------- WebSocket-Nachrichten ----------

class Hello(BaseModel):
    """Agent -> Server, erste Nachricht nach dem Verbindungsaufbau."""
    type: Literal["hello"] = "hello"
    protocol_version: int
    agent_version: str = Field(max_length=64)
    hostname: str = Field(max_length=255)
    # Ergänzt 2026-11-04 (abwärtskompatibel: ältere Agenten senden es nicht, ältere Server ignorieren es)
    platform: Literal["linux", "windows"] = "linux"
    # Ergänzt 2026-11-22 (abwärtskompatibel): Fähigkeiten des Agenten, z. B. ``FEATURE_SELF_UPDATE``
    features: list[Annotated[str, Field(max_length=32)]] = Field(default=[], max_length=32)


class Welcome(BaseModel):
    """Server -> Agent, Antwort auf ``hello``."""
    type: Literal["welcome"] = "welcome"
    protocol_version: int
    device_id: int
    server_time: str  # ISO 8601, UTC


class Error(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str = ""


class Ping(BaseModel):
    type: Literal["ping"] = "ping"


class Pong(BaseModel):
    type: Literal["pong"] = "pong"


class LocalUser(BaseModel):
    username: UserName
    uid: int = Field(ge=1000)
    full_name: str = Field(default="", max_length=255)


class ReportUsers(BaseModel):
    """Agent -> Server: lokale Benutzer mit UID >= 1000."""
    type: Literal["report_users"] = "report_users"
    users: list[LocalUser] = Field(max_length=500)


# ---------- Chat & Verlängerungen ----------
# Der Agent leitet Nachrichten der Tray-App weiter und puffert sie offline. ``client_msg_id``
# macht das Senden idempotent: Der Server bestätigt jede Nachricht mit ``ack`` (auch Duplikate),
# erst danach entfernt der Agent sie aus seiner Warteschlange.

MAX_BODY = 2000


class ChatSend(BaseModel):
    """Agent -> Server: Textnachricht eines Kindes (``username`` = Linux-User)."""
    type: Literal["chat_send"] = "chat_send"
    client_msg_id: str = Field(min_length=8, max_length=64)
    username: str = Field(max_length=64)
    body: str = Field(min_length=1, max_length=MAX_BODY)


class ExtensionRequest(BaseModel):
    """Agent -> Server: Verlängerungsanfrage (mehr Minuten und/oder späteres Fensterende)."""
    type: Literal["extension_request"] = "extension_request"
    client_msg_id: str = Field(min_length=8, max_length=64)
    username: str = Field(max_length=64)
    day: date  # lokaler Kalendertag, für den die Verlängerung gelten soll
    minutes: int = Field(default=0, ge=0, le=720)
    window_end: time | None = None
    reason: str = Field(min_length=1, max_length=MAX_BODY)
    # Ergänzt 2026-10-20: "games" = mehr Spielzeit (nur Minuten, kein Fensterende)
    target: Literal["screen", "games"] = "screen"


# "usb" (ergänzt 2026-11-30): Datenträger, ``key`` = ``usb:<Seriennummer>`` (nur Agenten mit ``FEATURE_USB`` an
# Server, deren Policy ``usb_allowed`` enthält)
AccessKind = Literal["program", "domain", "usb"]
AccessScope = Literal["permanent", "today"]


class AccessRequest(BaseModel):
    """Agent -> Server: Freigabe eines gesperrten Programms bzw. einer Website anfragen (ergänzt
    2026-10-20). ``key`` wie im Sperrprotokoll (``exe:``/``flatpak:``/``domain:``); Name und Schlüssel
    stammen aus der Sperrliste des Agenten, nicht aus der Eingabe des Kindes. Grund optional."""
    type: Literal["access_request"] = "access_request"
    client_msg_id: str = Field(min_length=8, max_length=64)
    username: str = Field(max_length=64)
    access_kind: AccessKind
    key: str = Field(min_length=5, max_length=512)
    name: str = Field(min_length=1, max_length=255)
    reason: str = Field(default="", max_length=MAX_BODY)


MAX_CHORE_NOTE = 200


class ChoreDone(BaseModel):
    """Agent -> Server: Das Kind meldet eine Aufgabe als erledigt (K6, ergänzt 2026-11-30; nur Agenten mit
    ``FEATURE_CHORES``). ``day`` = lokaler Tag der Meldung (zählt gegen „N× pro Tag“), ``note`` optional."""
    type: Literal["chore_done"] = "chore_done"
    client_msg_id: str = Field(min_length=8, max_length=64)
    username: str = Field(max_length=64)
    chore_id: int = Field(ge=1)
    day: date
    note: str = Field(default="", max_length=MAX_CHORE_NOTE)


class ChatSync(BaseModel):
    """Agent -> Server: Verlauf ab ``after_id`` für einen Linux-User anfordern."""
    type: Literal["chat_sync"] = "chat_sync"
    username: str = Field(max_length=64)
    after_id: int = Field(default=0, ge=0)


ACK_RATE_LIMITED = "rate_limited"


class Ack(BaseModel):
    """Server -> Agent: Bestätigung für ``chat_send``/``extension_request``/``access_request``/``chore_done``.

    ``ok=False`` mit ``error`` = endgültig abgelehnt (z. B. User keinem Kind zugeordnet);
    der Agent verwirft die Nachricht dann ebenfalls. Bei ``error=ACK_RATE_LIMITED`` (zu viele Nachrichten
    des Kindes in kurzer Zeit) zeigt der Agent dem Kind einen Hinweis in der Tray-App (ergänzt 2026-11-23;
    ältere Agenten verwerfen still). Unbekannte Fehlercodes behandelt der Agent wie bisher.
    """
    type: Literal["ack"] = "ack"
    client_msg_id: str
    ok: bool
    message_id: int | None = None
    error: str = ""


class ChatMessage(BaseModel):
    """Server -> Agent: Chat-Eintrag (neu oder aktualisiert, z. B. Entscheidung einer Anfrage).

    Der Agent ersetzt Einträge mit gleicher ``id`` (Upsert).
    """
    type: Literal["chat_message"] = "chat_message"
    id: int
    child_id: int
    from_child: bool
    sender_name: str
    kind: Literal["text", "extension_request", "access_request", "chore_done"]
    body: str
    created_at: datetime  # UTC
    request_day: date | None = None
    requested_minutes: int | None = None
    requested_window_end: time | None = None
    status: Literal["pending", "approved", "rejected", "expired"] | None = None
    approved_minutes: int | None = None
    approved_window_end: time | None = None
    request_target: Literal["screen", "games"] | None = None   # extension_request: Bildschirm- oder Spielzeit
    # Nur für access_request (Freigabe-Anfrage):
    access_kind: AccessKind | None = None
    access_key: str | None = None
    access_name: str | None = None
    access_scope: AccessScope | None = None   # bei Genehmigung: dauerhaft bzw. nur heute
    # Nur für chore_done (Aufgabe erledigt, ergänzt 2026-11-30): ``requested_minutes`` = Wert der Aufgabe,
    # ``approved_minutes`` = gutgeschrieben, ``credit_day`` = Tag der Gutschrift (heute oder morgen),
    # ``credit_capped`` = wegen der Obergrenze je Tag gekappt
    chore_name: str | None = None
    chore_games: bool | None = None
    credit_day: date | None = None
    credit_capped: bool | None = None


# ---------- Policy & Nutzungszeit ----------
# Der Server sendet nach ``welcome`` und nach jeder Änderung die vollständige ``policy`` des
# Geräts. ``version`` ist ein Hash des Inhalts; der Agent bestätigt mit ``policy_ack``, cacht die
# Policy lokal und setzt sie auch offline durch. Linux-User, die nicht in ``users`` stehen, sind
# nicht eingeschränkt.
#
# Nutzungszeit: Der Agent meldet je (Linux-User, Tag) seine *absolute* lokal gezählte Zeit
# (idempotent, Server übernimmt das Maximum). Für die geräteübergreifende Summe sendet der Server
# je Kind ``usage_update`` mit der Zeit *aller anderen* Geräte; effektive Nutzung = eigene
# Zählung + ``others_seconds``.


MAX_BLOCKS = 3


class Block(BaseModel):
    """Sperrzeit innerhalb eines Tages (Beginn < Ende, nicht über Mitternacht), z. B. Schule. Protokoll 2."""
    start: time
    end: time
    name: str = Field(default="", max_length=40)


class DayRule(BaseModel):
    weekday: int = Field(ge=0, le=6)  # 0 = Montag
    quota_minutes: int = Field(ge=0)
    window_start: time
    # Ende < Beginn (ab Protokoll 2): Fenster endet am Folgetag (über Mitternacht)
    window_end: time
    # Spiele-Limit (ergänzt 2026-10-20): höchstens so viele Minuten Spiele am Tag, innerhalb der
    # Bildschirmzeit; None = kein eigenes Limit
    game_minutes: int | None = Field(default=None, ge=0)
    blocks: list[Block] = Field(default=[], max_length=MAX_BLOCKS)   # Sperrzeiten (Protokoll 2)


class DayOverride(BaseModel):
    day: date
    extra_minutes: int = Field(default=0, ge=0)
    window_end_override: time | None = None
    extra_game_minutes: int = Field(default=0, ge=0)   # Spielzeit-Gutschrift


ProgramMode = Literal["off", "audit", "enforce"]
WebMode = Literal["off", "whitelist", "blacklist"]


class BlocklistRef(BaseModel):
    """Sperrliste, die der Agent unter ``LISTS_PATH/<id>`` abholt (eine Domain je Zeile)."""
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")  # auch Dateiname im Cache
    sha256: str = ""  # leer = auf dem Server noch nicht verfügbar
    name: str = ""
    report: bool = True  # Treffer ins Sperrprotokoll (False bei Werbe-/Tracker-Listen: zu viele)


class WebFilter(BaseModel):
    """Website-Filter eines Kindes. ``allow`` enthält bereits die Domains gewählter Bundles.
    Domains gelten inkl. aller Subdomains."""
    mode: WebMode = "off"
    allow: list[str] = []
    deny: list[str] = []
    lists: list[BlocklistRef] = []   # nur im Blacklist-Modus relevant
    safesearch: bool = True          # Google/Bing/DuckDuckGo SafeSearch, YouTube eingeschränkt


class TempGrant(BaseModel):
    """Freigabe „nur heute“: ``key`` (``exe:``/``flatpak:``/``domain:``) gilt am lokalen Tag ``day`` –
    der Agent wertet das auch offline aus (Ablauf um Mitternacht)."""
    key: str = Field(max_length=512)
    day: date


class AppLimit(BaseModel):
    """Limit je Programm/Kategorie (ergänzt 2026-11-25): höchstens ``minutes`` am Tag für ein Programm (App-Schlüssel)
    oder eine Kategorie (``cat:browser`` usw., siehe ``kidctl_common.applimits``). ``name`` = Anzeigename des Programms
    (bei Kategorien leer, der Agent übersetzt selbst)."""
    key: str = Field(max_length=512)
    minutes: int = Field(ge=0, le=24 * 60)
    name: str = Field(default="", max_length=255)


LimitSeconds = dict[Annotated[str, Field(max_length=512)], Annotated[int, Field(ge=0, le=2 * 86400)]]


class ChoreDef(BaseModel):
    """Aufgabe für die Tray-App (K6, ergänzt 2026-11-30). ``per_day`` = höchstens so oft je Tag, 0 = einmalig.
    ``used`` = offene und bestätigte Meldungen am Tag ``ChildPolicy.chore_day`` (einmalig: insgesamt)."""
    id: int
    name: str = Field(max_length=100)
    minutes: int = Field(ge=1, le=240)
    games: bool = False
    per_day: int = Field(default=1, ge=0, le=20)
    used: int = Field(default=0, ge=0)


class ChildPolicy(BaseModel):
    id: ChildId
    name: str
    rules: list[DayRule]
    exceptions: list[DayOverride] = []
    # Programm-Whitelist: off = keine Kontrolle, audit = nur protokollieren, enforce = sperren
    program_mode: ProgramMode = "off"
    allowed_programs: list[str] = []  # App-Schlüssel (siehe AppEntry.key), zusätzlich zur Basisliste
    web: WebFilter = WebFilter()
    # „Jetzt sperren“ der Eltern: gesperrt bis ``locked_until`` (UTC) bzw. bis zur Freigabe (None).
    # Läuft auch offline ab – der Agent vergleicht mit der Systemuhr.
    locked: bool = False
    locked_until: datetime | None = None
    lock_grace_seconds: int = Field(default=60, ge=0, le=7200)  # Vorwarnung bis zur Abmeldung
    # Familienpause mit Ausnahmen (ergänzt 2026-12-30): Während der Sperre bleiben Sitzung und Anmeldung möglich, es
    # laufen aber nur ``free_apps`` (vom Agenten geprüft). Ältere Agenten ignorieren das Feld und sperren ganz.
    lock_free_apps: bool = False
    temp_grants: list[TempGrant] = []  # Freigaben „nur heute“ (ergänzt 2026-10-20)
    # Apps, die zusätzlich zur Kategorie „Spiele“ als Spiel zählen (ergänzt 2026-11-06, App-Schlüssel)
    game_apps: list[str] = []
    # „Zählt nicht“-Programme (ergänzt 2026-11-25, App-Schlüssel): laufen nur sie, verbrauchen sie keine
    # Bildschirmzeit. Ältere Agenten ignorieren das Feld (zählen alles). Browser usw. prüft der Agent nochmals
    # (``kidctl_common.freeapps``).
    free_apps: list[Annotated[str, Field(max_length=512)]] = Field(default=[], max_length=2000)
    # Limits je Programm/Kategorie (ergänzt 2026-11-25); ältere Agenten ignorieren das Feld
    app_limits: list[AppLimit] = Field(default=[], max_length=20)
    # Aufgaben (K6, ergänzt 2026-11-30); ältere Agenten ignorieren die Felder. Zählung und Rest gelten für
    # ``chore_day``; ``chore_left_minutes`` = heute noch verdienbar (None = keine Obergrenze).
    chores: list[ChoreDef] = Field(default=[], max_length=50)
    chore_day: date | None = None
    chore_left_minutes: int | None = None
    # Vertrauensmodus (K13, ergänzt 2026-11-30): Kontingent, Spiele- und Programm-Limits nur warnen statt abmelden/
    # schließen; nach ``trust_cap_minutes`` Überziehung (None = keine Notbremse) doch hart. Ältere Agenten ignorieren
    # die Felder (setzen hart durch).
    trust_mode: bool = False
    trust_cap_minutes: int | None = Field(default=None, ge=0, le=480)
    # USB-Datenträger (ergänzt 2026-11-30): True = Datenträger, Abbilder, CD/DVD, SD-Karten und Handys sind für dieses
    # Kind gesperrt, außer den in ``Policy.usb_allowed`` erlaubten Geräten. Ältere Agenten ignorieren das Feld.
    usb_block: bool = False

    def programs_on(self, day: date) -> list[str]:
        """Freigegebene Programme an ``day``: dauerhafte plus „nur heute“."""
        return self.allowed_programs + [g.key for g in self.temp_grants
                                        if g.day == day and not g.key.startswith("domain:")]

    def web_on(self, day: date) -> WebFilter:
        """Website-Filter an ``day``: Freigaben „nur heute“ zusätzlich in ``allow``."""
        extra = [g.key[7:] for g in self.temp_grants if g.day == day and g.key.startswith("domain:")]
        if not extra or self.web.mode == "off":
            return self.web
        return self.web.model_copy(update={"allow": sorted(set(self.web.allow) | set(extra))})


class Policy(BaseModel):
    """Server -> Agent: vollständige Policy für dieses Gerät."""
    type: Literal["policy"] = "policy"
    version: str
    timezone: str  # Tageswechsel/Zeitfenster in dieser Zone (z. B. Europe/Berlin)
    users: dict[UserName, ChildId]  # Linux-Username -> Kind-ID
    children: list[ChildPolicy]
    # Ruhemodus (Abo abgelaufen): ``users`` und ``children`` sind leer – damit heben auch ältere Agenten alle
    # Einschränkungen auf (nicht zugeordnete User werden nie eingeschränkt). ``paused_users`` nennt die sonst
    # zugeordneten User, damit neuere Tray-Apps „KidCTL pausiert“ zeigen.
    paused: bool = False
    paused_users: list[UserName] = Field(default=[], max_length=200)
    # Erlaubte Datenträger der Familie (Seriennummern, normalisiert) – ergänzt 2026-11-30. ``None`` = Server kennt
    # USB-Datenträger nicht: dann meldet der Agent keine Geräte und fragt nichts an.
    usb_allowed: list[Annotated[str, Field(max_length=128)]] | None = Field(default=None, max_length=500)


class Relocate(BaseModel):
    """Server -> Agent: Der Server zieht um. Der Agent übernimmt die neue Adresse nur, wenn er sich dort mit seinem
    Geräte-Token erfolgreich anmeldet (``welcome``); sonst bleibt er beim bisherigen Server. Ältere Agenten
    ignorieren die Nachricht."""
    type: Literal["relocate"] = "relocate"
    server_url: str = Field(max_length=255, pattern=r"^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$")


# ---------- Update auf Knopfdruck ----------
# Der Server löst nur aus; Paket, Quelle und Befehl legt ausschließlich der Agent fest (eigenes Paket aus der fest
# eingerichteten, signierten Quelle). Ältere Agenten ignorieren ``update_now`` und melden die Fähigkeit nicht.

FEATURE_SELF_UPDATE = "self_update"
FEATURE_FREE_APPS = "free_apps"   # Agent wertet ``ChildPolicy.free_apps`` aus (ab 0.48)
FEATURE_APP_LIMITS = "app_limits"   # Agent wertet ``ChildPolicy.app_limits`` aus (ab 0.48)
FEATURE_CHORES = "chores"   # Tray-App meldet Aufgaben (``chore_done``), Agent zeigt ``chore_done``-Einträge (ab 0.50)
FEATURE_TRUST = "trust"   # Agent wertet ``ChildPolicy.trust_mode``/``trust_cap_minutes`` aus (ab 0.50)
FEATURE_AI_CATEGORY = "ai_category"   # Agent kennt das Limit ``cat:ai`` (ab 0.54)
FEATURE_USB = "usb"   # Agent sperrt USB-Datenträger (``usb_block``/``usb_allowed``), meldet ``media_report`` (ab 0.50)
FEATURE_PAUSE = "family_pause"   # Agent wertet ``ChildPolicy.lock_free_apps`` aus (ab 0.54)


class UpdateNow(BaseModel):
    """Server -> Agent: kidCTL jetzt aktualisieren (bewusst ohne weitere Felder)."""
    type: Literal["update_now"] = "update_now"


class UpdateStatus(BaseModel):
    """Agent -> Server: Stand des angestoßenen Updates. Erfolg zeigt sich an der neuen Version im nächsten ``hello``
    (Paket-Update startet den Agenten neu); ``current`` = kein neueres Paket in der Quelle."""
    type: Literal["update_status"] = "update_status"
    state: Literal["running", "failed", "current"]
    detail: str = Field(default="", max_length=300)


MEDIA_KINDS = ("disk", "card", "optical", "phone")
USB_SERIAL_PATTERN = r"^[A-Z0-9._-]{4,128}$"


def normalize_serial(raw: str | None) -> str | None:
    """Seriennummer in einheitlicher Schreibweise (Großbuchstaben, ohne Leer-/Sonderzeichen, Windows-Suffix ``&0``
    entfernt) oder ``None``, wenn sie fehlt bzw. offensichtlich nicht eindeutig ist."""
    if not raw:
        return None
    s = raw.strip().upper()
    if "&" in s:   # Windows-Ersatz-ID (zweites Zeichen „&“) bzw. Instanz-Suffix „&0“
        if len(s) > 1 and s[1] == "&":
            return None
        s = s.split("&", 1)[0]
    s = "".join(c for c in s if c.isalnum() or c in "._-")[:128]
    if len(s) < 4 or len(set(s)) <= 2 or s in NOT_UNIQUE_SERIALS:
        return None
    return s


# Seriennummern, die viele billige Geräte gemeinsam haben (nicht eindeutig)
NOT_UNIQUE_SERIALS = frozenset({"0123456789ABCDEF", "123456789ABCDEF", "0000000000000001", "1234567890",
                                "123456789", "0123456789", "AAAAAAAAAAAA", "DEADBEEF", "CAFEBABE"})


class MediaDevice(BaseModel):
    """Vom Agenten gesehener Datenträger. ``serial`` = normalisierte Seriennummer (``None`` = nicht eindeutig)."""
    serial: str | None = Field(default=None, pattern=USB_SERIAL_PATTERN)
    kind: Literal["disk", "card", "optical", "phone"] = "disk"
    vendor: str = Field(default="", max_length=64)
    model: str = Field(default="", max_length=128)
    size_bytes: int = Field(default=0, ge=0)


class MediaReport(BaseModel):
    """Agent -> Server: gerade angeschlossene Datenträger (nur wenn die Policy ``usb_allowed`` enthält)."""
    type: Literal["media_report"] = "media_report"
    devices: list[MediaDevice] = Field(max_length=50)


class PolicyAck(BaseModel):
    """Agent -> Server: Policy ``version`` übernommen und gecacht."""
    type: Literal["policy_ack"] = "policy_ack"
    version: str = Field(max_length=64)


class UsageEntry(BaseModel):
    username: str = Field(max_length=64)
    day: date
    seconds: int = Field(ge=0, le=2 * 86400)
    game_seconds: int = Field(default=0, ge=0, le=2 * 86400)  # davon mit laufendem Spiel (ergänzt 2026-10-20)
    # Zeit je Limit (``AppLimit.key``) an diesem Tag (ergänzt 2026-11-25)
    limit_seconds: LimitSeconds = Field(default={}, max_length=20)


class UsageReport(BaseModel):
    """Agent -> Server: absolute Nutzungszeit je (User, Tag) auf diesem Gerät."""
    type: Literal["usage_report"] = "usage_report"
    entries: list[UsageEntry] = Field(max_length=200)


class UsageUpdate(BaseModel):
    """Server -> Agent: Nutzungszeit des Kindes an ``day`` auf allen *anderen* Geräten."""
    type: Literal["usage_update"] = "usage_update"
    child_id: int
    day: date
    others_seconds: int
    others_game_seconds: int = 0
    others_limit_seconds: dict[str, int] = {}   # je Limit (ergänzt 2026-11-25)
    # davon Nintendo Switch (Protokoll 3): ist in ``others_seconds`` und ``others_game_seconds`` schon enthalten
    switch_seconds: int = Field(default=0, ge=0, le=2 * 86400)


# ---------- Programme ----------
# App-Schlüssel: "exe:<realpath>" (Pacman/AUR, Binary des .desktop-Eintrags) oder
# "flatpak:<app-id>" (systemweites Flatpak).


# Steam ist für Eltern ein einziges Programm, die Schlüssel unterscheiden sich aber je Plattform. Eine Freigabe wird
# unter STEAM_KEY gespeichert, der Windows-Agent bezieht sie auf sein per Registry (HKLM) erkanntes Steam.
STEAM_KEY = "exe:/usr/bin/steam"
STEAM_KEYS = (STEAM_KEY, "exe:/usr/games/steam", "flatpak:com.valvesoftware.Steam", "snap:steam")


def is_steam_key(key: str) -> bool:
    return key in STEAM_KEYS or (key.startswith("exe:") and key.lower().endswith("\\steam.exe"))


class AppEntry(BaseModel):
    key: str = Field(max_length=512)
    name: str = Field(max_length=255)
    icon: str = Field(default="", max_length=255)
    desktop_id: str = Field(default="", max_length=255)
    # freedesktop-Kategorien (z. B. Game, Education, Settings) – für die Gruppierung im WebUI
    categories: list[Annotated[str, Field(max_length=64)]] = Field(default=[], max_length=20)
    # Ergänzt 2026-10-21: ``name`` bevorzugt deutsch (Name[de]), ``name_en`` = Name ohne Sprachzusatz
    name_en: str = Field(default="", max_length=255)


class ReportApps(BaseModel):
    """Agent -> Server: installierte Anwendungen (systemweite .desktop-Einträge)."""
    type: Literal["report_apps"] = "report_apps"
    apps: list[AppEntry] = Field(max_length=2000)


class BlockedEvent(BaseModel):
    username: str = Field(max_length=64)
    at: datetime  # UTC
    kind: Literal["program", "domain"] = "program"
    key: str = Field(max_length=512)    # App-Schlüssel, "exe:<pfad>" bzw. "domain:<name>"
    name: str = Field(max_length=255)   # Anzeigename (aus .desktop oder Dateiname)
    detail: str = Field(default="", max_length=255)  # z. B. „interaktive Shell“ (deutsch, Rückfall)
    audit: bool = False                 # nur protokolliert, nicht gesperrt
    # Ergänzt 2026-10-21: sprachneutrale Begründung, vom Server je Elternteil übersetzt
    detail_code: str = Field(default="", max_length=32)   # z. B. "script", "blocklist"
    detail_arg: str = Field(default="", max_length=255)   # Parameter, z. B. "bash", Name der Sperrliste


class BlockedReport(BaseModel):
    """Agent -> Server: gesperrte (bzw. im Protokollmodus erkannte) Aktionen."""
    type: Literal["blocked"] = "blocked"
    events: list[BlockedEvent] = Field(max_length=500)


# ---------- Programmzeit ----------
# Wie lange eine App während gezählter Bildschirmzeit geöffnet war (parallel geöffnete Apps
# zählen jeweils). Absolute Zählerstände je (User, Tag, App) wie bei usage_report.


class AppUsageEntry(BaseModel):
    username: str = Field(max_length=64)
    day: date
    key: str = Field(max_length=512)   # App-Schlüssel oder Spiel "game:steam:<id>" / "game:heroic:<quelle>:<id>"
    seconds: int = Field(ge=0, le=2 * 86400)
    name: str = Field(default="", max_length=255)  # Anzeigename für Spiele (nicht im Katalog)


class PlayingEntry(BaseModel):
    """Gerade laufendes Spiel eines Users (Name stammt aus Dateien des Kindes – nur Anzeige)."""
    username: str = Field(max_length=64)
    key: str = Field(max_length=512)
    name: str = Field(max_length=255)


class AppUsageReport(BaseModel):
    type: Literal["app_usage_report"] = "app_usage_report"
    entries: list[AppUsageEntry] = Field(max_length=2000)
    # Abwärtskompatibel ergänzt (2026-10-19): ältere Server ignorieren das Feld
    playing: list[PlayingEntry] = Field(default=[], max_length=200)


# ---------- Integrität ----------
# Der Agent prüft regelmäßig, ob seine Schutzmaßnahmen intakt sind, repariert, was er selbst
# verwaltet (nftables, Resolver, Mounts), und meldet den Zustand bei Änderung und nach jedem
# Verbindungsaufbau. Der Server alarmiert die Eltern bei neu fehlschlagenden Prüfungen.


class IntegrityCheck(BaseModel):
    id: str = Field(max_length=64)       # z. B. "pam", "nsswitch", "dns:1"
    label: str = Field(max_length=255)
    ok: bool
    detail: str = Field(default="", max_length=500)


class IntegrityReport(BaseModel):
    type: Literal["integrity"] = "integrity"
    checks: list[IntegrityCheck] = Field(max_length=100)


AgentMessage = Annotated[
    Union[Hello, Ping, Pong, ReportUsers, ChatSend, ExtensionRequest, AccessRequest, ChoreDone, ChatSync, PolicyAck,
          UsageReport, ReportApps, BlockedReport, IntegrityReport, AppUsageReport,
          UpdateStatus, MediaReport],
    Field(discriminator="type")]
ServerMessage = Annotated[
    Union[Welcome, Error, Ping, Pong, Ack, ChatMessage, Policy, UsageUpdate, Relocate, UpdateNow],
    Field(discriminator="type")]

agent_message_adapter: TypeAdapter[AgentMessage] = TypeAdapter(AgentMessage)
server_message_adapter: TypeAdapter[ServerMessage] = TypeAdapter(ServerMessage)
