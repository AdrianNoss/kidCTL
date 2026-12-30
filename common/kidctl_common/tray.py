"""Lokales Protokoll Tray-App <-> Agent (Unix-Socket, eine JSON-Nachricht pro Zeile).

Der Agent bestimmt den User ausschließlich über ``SO_PEERCRED`` (UID des verbundenen
Prozesses) – die Tray-App kann nicht im Namen eines anderen Users sprechen. Nicht zugeordnete
User erhalten ``state`` mit ``restricted=False`` und sonst nichts.

Ablauf: Tray sendet ``hello``; Agent antwortet mit ``state`` und ``chat`` (Verlauf) und schickt
danach von sich aus ``state`` (bei Änderung, spätestens alle 30 s), ``chat_message`` (neu/
geändert) und ``open_request_dialog`` (Klick auf „Verlängerung anfordern“ in der Warnung) bzw.
``open_access_dialog`` (Klick auf „Freigabe anfragen“ bei einer Sperre). ``get_blocked`` liefert die
kürzlich gesperrten Programme/Websites (``blocked``), ``access_request`` fragt eine Freigabe an, ``chore_done``
meldet eine Aufgabe als erledigt (Liste in ``state.chores``).
"""

from __future__ import annotations

from datetime import datetime, time
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

from .protocol import MAX_BODY, MAX_CHORE_NOTE, AccessKind, Block, ChatMessage

TRAY_PROTOCOL_VERSION = 1
SOCKET_PATH = "/run/kidctl/tray.sock"
# Windows: Named Pipe (QLocalSocket verbindet mit dem Namen nach \\.\pipe\)
PIPE_NAME = "kidctl-tray"


# ---------- Tray -> Agent ----------

class TrayHello(BaseModel):
    """``tray_icon``: Ist das Tray-Symbol sichtbar (unter GNOME nur mit AppIndicator-Erweiterung)? Ändert sich
    das, sendet die Tray-App ``hello`` erneut. ``None`` = ältere Tray-App."""
    type: Literal["hello"] = "hello"
    version: int = TRAY_PROTOCOL_VERSION
    tray_icon: bool | None = None


class TrayChatSend(BaseModel):
    type: Literal["chat_send"] = "chat_send"
    body: str = Field(min_length=1, max_length=MAX_BODY)


class TrayExtensionRequest(BaseModel):
    """Verlängerung für heute: mehr Minuten und/oder späteres Fensterende, Begründung Pflicht.
    ``target="games"``: mehr Spielzeit (nur Minuten)."""
    type: Literal["extension_request"] = "extension_request"
    minutes: int = Field(default=0, ge=0, le=720)
    window_end: time | None = None
    reason: str = Field(min_length=1, max_length=MAX_BODY)
    target: Literal["screen", "games"] = "screen"


class TrayGetBlocked(BaseModel):
    """Liste kürzlich gesperrter Programme/Websites anfordern (Antwort: ``blocked``)."""
    type: Literal["get_blocked"] = "get_blocked"


class TrayAction(BaseModel):
    """Klick auf den Knopf einer Benachrichtigung (Windows: Toasts zeigt die Tray-App, siehe ``TrayNotify``)."""
    type: Literal["action"] = "action"
    id: str = Field(max_length=64)


class TrayAccessRequest(BaseModel):
    """Freigabe für einen Eintrag der Sperrliste anfragen; Grund optional."""
    type: Literal["access_request"] = "access_request"
    key: str = Field(max_length=512)
    reason: str = Field(default="", max_length=MAX_BODY)


class TrayChoreDone(BaseModel):
    """Aufgabe als erledigt melden (K6, ergänzt 2026-11-30); Kurztext optional."""
    type: Literal["chore_done"] = "chore_done"
    chore_id: int = Field(ge=1)
    note: str = Field(default="", max_length=MAX_CHORE_NOTE)


# ---------- Agent -> Tray ----------

class TrayLimit(BaseModel):
    """Limit je Programm/Kategorie für die Anzeige (Name bereits übersetzt)."""
    name: str
    minutes: int
    used_seconds: int = 0


class TrayChore(BaseModel):
    """Aufgabe für den Dialog „Aufgabe erledigt“; ``available`` False = heute schon gemeldet bzw. offen."""
    id: int
    name: str
    minutes: int
    games: bool = False
    once: bool = False
    available: bool = True


class TrayState(BaseModel):
    type: Literal["state"] = "state"
    restricted: bool                 # False: User ist keinem Kind zugeordnet
    child_name: str = ""
    allowed: bool = True
    remaining_seconds: int = 0
    reason: str | None = None        # quota | window_not_open | window_closed | locked | blocked
    used_seconds: int = 0
    allowed_minutes: int = 0         # Kontingent heute inkl. Gutschrift
    window_start: time | None = None
    window_end: time | None = None
    online: bool = False             # Agent mit Server verbunden
    pending_outbox: int = 0          # noch nicht zugestellte Nachrichten/Anfragen
    game_limit_minutes: int | None = None   # Spiele-Limit heute inkl. Gutschrift (None = keins)
    game_used_seconds: int = 0
    # Abmeldung in so vielen Sekunden (Countdown nach Zeitende bzw. „Jetzt sperren“), sonst None.
    # Windows: Die Tray-App zeigt die letzte Minute als eigenes Fenster im Vordergrund.
    logout_in_seconds: int | None = None
    gaming: bool = False   # gerade läuft ein Spiel (Windows: letzte Minute Spielzeit als Fenster)
    paused: bool = False   # Ruhemodus (Abo der Familie abgelaufen): keine Einschränkungen, Tray zeigt „pausiert“
    # Sperrzeiten (ergänzt 2026-11-23): laufende Sperrzeit, alle Sperrzeiten heute, Ende des erlaubten Abschnitts
    block: Block | None = None
    blocks: list[Block] = []
    until: time | None = None
    # „Zählt nicht“ (ergänzt 2026-11-25): gerade laufen nur Programme, die keine Bildschirmzeit verbrauchen
    free: bool = False
    limits: list[TrayLimit] = []   # Limits je Programm/Kategorie (ergänzt 2026-11-25)
    # Aufgaben (K6, ergänzt 2026-11-30): leer = keine Aufgaben (Menüeintrag ausblenden); ``chores_left_minutes`` =
    # heute noch verdienbar (None = keine Obergrenze)
    chores: list[TrayChore] = []
    chores_left_minutes: int | None = None
    # Vertrauensmodus (K13, ergänzt 2026-11-30): ``remaining_seconds`` ist dann der Rest des Kontingents,
    # ``over_seconds``/``game_over_seconds`` die Überziehung (Limits je Programm: ``limits[].used_seconds``)
    trust: bool = False
    over_seconds: int = 0
    game_over_seconds: int = 0
    # Nintendo Switch (Phase 2, ergänzt 2026-12-05): Anteil an ``used_seconds``/``game_used_seconds``
    switch_seconds: int = 0
    # Familienpause mit Ausnahmen (ergänzt 2026-12-30): nur erlaubte Programme laufen; Ende (None = bis zur Freigabe)
    family_pause: bool = False
    family_pause_until: datetime | None = None


class TrayChat(BaseModel):
    """Vollständiger Verlauf (nach ``hello``)."""
    type: Literal["chat"] = "chat"
    messages: list[ChatMessage]


class TrayChatMessage(BaseModel):
    type: Literal["chat_message"] = "chat_message"
    message: ChatMessage


class TrayQueued(BaseModel):
    """Bestätigung: Nachricht/Anfrage liegt in der Warteschlange des Agenten."""
    type: Literal["queued"] = "queued"
    kind: Literal["chat_send", "extension_request", "access_request", "chore_done"]
    online: bool


class TrayOpenRequestDialog(BaseModel):
    type: Literal["open_request_dialog"] = "open_request_dialog"
    target: Literal["screen", "games"] = "screen"


class BlockedItem(BaseModel):
    """Kürzlich gesperrtes Programm bzw. Website (Websites zusammengefasst je Hauptdomain)."""
    access_kind: AccessKind
    key: str
    name: str
    last_at: datetime          # UTC
    count: int = 1
    pending: bool = False      # schon angefragt, Antwort steht aus


class TrayBlocked(BaseModel):
    type: Literal["blocked"] = "blocked"
    items: list[BlockedItem]


class TrayOpenAccessDialog(BaseModel):
    """Klick auf „Freigabe anfragen“ in der Sperr-Benachrichtigung."""
    type: Literal["open_access_dialog"] = "open_access_dialog"
    item: BlockedItem


class TrayNotify(BaseModel):
    """Benachrichtigung anzeigen (Windows: Der Agent läuft als Dienst ohne Desktop, die Tray-App zeigt den Toast).
    ``action_id``/``action_label``: optionaler Knopf; ein Klick sendet ``TrayAction(id=action_id)``."""
    type: Literal["notify"] = "notify"
    title: str = Field(max_length=255)
    body: str = Field(max_length=MAX_BODY)
    critical: bool = False
    action_id: str | None = Field(default=None, max_length=64)
    action_label: str = Field(default="", max_length=128)


class TrayError(BaseModel):
    type: Literal["error"] = "error"
    message: str


TrayToAgent = Annotated[Union[TrayHello, TrayChatSend, TrayExtensionRequest, TrayGetBlocked, TrayAccessRequest,
                              TrayAction, TrayChoreDone],
                        Field(discriminator="type")]
AgentToTray = Annotated[Union[TrayState, TrayChat, TrayChatMessage, TrayQueued, TrayOpenRequestDialog,
                              TrayBlocked, TrayOpenAccessDialog, TrayNotify, TrayError], Field(discriminator="type")]

tray_to_agent = TypeAdapter(TrayToAgent)
agent_to_tray = TypeAdapter(AgentToTray)
