"""Programm-Whitelist: App-Katalog der Geräte, Freigaben je Kind, Sperrprotokoll."""

from __future__ import annotations

import ntpath
import posixpath
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from kidctl_common import protocol as p
from kidctl_common.ai import is_ai_app
from kidctl_common.freeapps import never_free

from .chat import device_ids_for_child
from .i18n import N_, _
from .models import BlockedEvent, ChildAppRule, ChildCustomProgram, ChildGameApp, ChildProgram, Device, DeviceApp, DeviceUser

MODES = {"off": N_("Aus"), "audit": N_("Nur protokollieren"), "enforce": N_("Sperren")}
MAX_EVENTS_PER_REPORT = 500
LOG_LIMIT = 50


def apply_app_report(db: Session, dev: Device, msg: p.ReportApps) -> None:
    """Katalog des Geräts vollständig ersetzen (der Agent meldet immer alles)."""
    db.execute(delete(DeviceApp).where(DeviceApp.device_id == dev.id))
    seen = set()
    for a in msg.apps:
        if a.key in seen:
            continue
        seen.add(a.key)
        db.add(DeviceApp(device_id=dev.id, key=a.key, name=a.name, icon=a.icon, desktop_id=a.desktop_id,
                         categories=";".join(a.categories), name_en=a.name_en))


def apply_blocked_report(db: Session, dev: Device, msg: p.BlockedReport) -> int:
    mapping = dict(db.execute(select(DeviceUser.username, DeviceUser.child_id)
                              .where(DeviceUser.device_id == dev.id)).all())
    n = 0
    for e in msg.events[:MAX_EVENTS_PER_REPORT]:
        child_id = mapping.get(e.username)
        if child_id is None:
            continue  # nicht zugeordnete User werden nicht protokolliert
        db.add(BlockedEvent(child_id=child_id, device_id=dev.id, username=e.username, at=_utc_naive(e.at),
                            kind=e.kind, key=e.key, name=e.name, detail=e.detail, audit=e.audit,
                            detail_code=e.detail_code, detail_arg=e.detail_arg))
        n += 1
    return n


def _utc_naive(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


@dataclass
class CatalogEntry:
    key: str
    name: str
    devices: int        # auf wie vielen Geräten des Kindes installiert
    allowed: bool
    missing: bool = False  # freigegeben, aber auf keinem Gerät (mehr) gemeldet
    group: str = "other"
    custom_id: int | None = None  # eigenes Programm der Eltern (löschbar)
    game: bool = False      # zählt als Spiel (von den Eltern markiert oder Kategorie „Spiele“)
    game_auto: bool = False  # Kategorie „Spiele“ – immer Spiel, nicht abwählbar
    note: str = ""          # unterscheidet gleichnamige Einträge einer Gruppe
    free: bool = False      # „zählt nicht“ (keine Bildschirmzeit, solange nur solche Programme laufen)
    free_locked: bool = False  # Browser, Terminal, Launcher …: nie ausnehmbar


# Gruppen der Programmliste: (ID, Anzeige, freedesktop-Kategorien) – erste passende Gruppe gewinnt
# (Spiele vor Lernen usw., weil viele Apps mehrere Kategorien tragen).
GROUPS = [
    ("game", N_("Spiele"), {"Game"}),
    ("ai", N_("KI"), set()),
    ("education", N_("Lernen"), {"Education", "Science"}),
    ("internet", N_("Internet & Kommunikation"), {"Network", "WebBrowser", "Email", "Chat", "InstantMessaging"}),
    ("office", N_("Büro"), {"Office"}),
    ("graphics", N_("Grafik"), {"Graphics"}),
    ("media", N_("Musik & Video"), {"AudioVideo", "Audio", "Video"}),
    ("development", N_("Entwicklung"), {"Development"}),
    ("terminal", N_("Terminal & Shells"), {"TerminalEmulator", "Shell"}),
    ("utility", N_("Werkzeuge"), {"Utility"}),
    ("system", N_("System & Einstellungen"), {"System", "Settings", "Monitor", "PackageManager"}),
]
GROUP_LABELS = {gid: label for gid, label, _cats in GROUPS} | {
    "custom": N_("Eigene Programme"), "other": N_("Sonstiges"), "missing": N_("Nicht mehr installiert")}
OPEN_GROUPS = {"game", "custom"}  # aufgeklappt; die übrigen Gruppen zeigen nur ihre Zahlen


def group_for(categories: str, key: str = "") -> str:
    cats = {c for c in categories.split(";") if c}
    if "Game" not in cats and is_ai_app(key):   # feste Kennungen, siehe ``kidctl_common.ai``
        return "ai"
    return next((gid for gid, _label, match in GROUPS if cats & match), "other")


def grouped_catalog(entries: list[CatalogEntry]) -> list[tuple[str, str, list[CatalogEntry]]]:
    """(ID, Anzeige, Einträge) in fester Reihenfolge, leere Gruppen weggelassen. Als Spiel markierte Programme
    (auch eigene) stehen unter „Spiele“, solange sie installiert sind."""
    order = ["custom"] + [gid for gid, _l, _c in GROUPS] + ["other", "missing"]
    by_group: dict[str, list[CatalogEntry]] = {}
    for e in entries:
        gid = "missing" if e.missing else "game" if e.game else "custom" if e.custom_id else e.group
        by_group.setdefault(gid, []).append(e)
    for group in by_group.values():
        names = Counter(e.name for e in group)
        for e in group:
            if names[e.name] > 1:
                e.note = re.split(r"[/\\_]", e.key.split(":", 1)[-1].rstrip("/\\"))[-1 if e.key.startswith("exe:") else 0]
    return [(gid, GROUP_LABELS[gid], sorted(by_group[gid], key=lambda e: e.name.lower()))
            for gid in order if gid in by_group]


def catalog_for_child(db: Session, child_id: int) -> list[CatalogEntry]:
    devices = device_ids_for_child(db, child_id)
    allowed = set(allowed_keys(db, child_id))
    games = set(game_keys(db, child_id))
    free = set(free_keys(db, child_id))
    cats: dict[str, set[str]] = {}
    entries: dict[str, CatalogEntry] = {}
    if devices:
        for app in db.scalars(select(DeviceApp).where(DeviceApp.device_id.in_(devices))):
            e = entries.get(app.key)
            auto = "Game" in (app.categories or "").split(";")
            cats.setdefault(app.key, set()).update(c for c in (app.categories or "").split(";") if c)
            if e is None:
                entries[app.key] = CatalogEntry(app.key, app.label, 1, app.key in allowed,
                                                group=group_for(app.categories or "", app.key),
                                                game=auto or app.key in games, game_auto=auto)
            else:
                e.devices += 1
                e.game_auto = e.game_auto or auto
                e.game = e.game or auto
    steam_row = _merge_steam(entries, allowed)
    for c in custom_programs(db, child_id):  # eigene Programme: Name der Eltern, eigene Gruppe
        e = entries.get(c.key)
        entries[c.key] = CatalogEntry(c.key, c.name, e.devices if e else 0, c.key in allowed, custom_id=c.id,
                                      game=c.key in games)
    for key in allowed - entries.keys():
        if steam_row and p.is_steam_key(key):
            continue   # gehört zur gemeinsamen Zeile „Steam“
        entries[key] = CatalogEntry(key, key.split(":", 1)[-1].rsplit("/", 1)[-1], 0, True, missing=True)
    for e in entries.values():
        e.free_locked = never_free(e.key, cats.get(e.key, ()))
        e.free = e.key in free and not e.free_locked and not e.game
    return sorted(entries.values(), key=lambda e: (not e.allowed, e.name.lower()))


def _merge_steam(entries: dict[str, CatalogEntry], allowed: set[str]) -> bool:
    """Steam-Einträge aller Plattformen zu einer Zeile zusammenfassen (gespeichert wird immer ``STEAM_KEY``)."""
    found = [e for key, e in entries.items() if p.is_steam_key(key)]
    if not found:
        return False
    for e in found:
        del entries[e.key]
    entries[p.STEAM_KEY] = CatalogEntry(p.STEAM_KEY, "Steam", sum(e.devices for e in found),
                                        any(p.is_steam_key(k) for k in allowed), group=found[0].group,
                                        game=any(e.game for e in found), game_auto=any(e.game_auto for e in found))
    return True


def name_lookup(db: Session):
    """``name_of(key, fallback)``: Programmname aus dem Katalog in der aktuellen Sprache (für Protokolle)."""
    names = {a.key: a.label for a in db.scalars(select(DeviceApp))}

    def name_of(key: str, fallback: str) -> str:
        return names.get(key, fallback)
    return name_of


def game_keys(db: Session, child_id: int) -> list[str]:
    return sorted(db.scalars(select(ChildGameApp.key).where(ChildGameApp.child_id == child_id)))


def set_games(db: Session, child_id: int, keys: set[str]) -> None:
    current = set(game_keys(db, child_id))
    for key in current - keys:
        db.execute(delete(ChildGameApp).where(ChildGameApp.child_id == child_id, ChildGameApp.key == key))
    for key in keys - current:
        db.add(ChildGameApp(child_id=child_id, key=key))


def free_keys(db: Session, child_id: int) -> list[str]:
    """„Zählt nicht“-Programme des Kindes (für Policy und Katalog)."""
    return sorted(db.scalars(select(ChildAppRule.key).where(ChildAppRule.child_id == child_id, ChildAppRule.free)))


def free_allowed(db: Session, child_id: int, keys: set[str], games: set[str]) -> set[str]:
    """Nur ausnehmbare Schlüssel: keine Spiele (markiert oder Kategorie „Spiele“), keine Browser, Terminals,
    Dateimanager, Entwicklungswerkzeuge oder Launcher (Schlüssel bzw. Kategorien laut Katalog der Geräte)."""
    cats: dict[str, set[str]] = {}
    devices = device_ids_for_child(db, child_id)
    if devices and keys:
        for key, categories in db.execute(select(DeviceApp.key, DeviceApp.categories)
                                          .where(DeviceApp.device_id.in_(devices), DeviceApp.key.in_(keys))):
            cats.setdefault(key, set()).update(c for c in (categories or "").split(";") if c)
    return {k for k in keys if k not in games and "Game" not in cats.get(k, ()) and not never_free(k, cats.get(k, ()))}


def free_old_devices(devices) -> list[str]:
    """Geräte, deren Agent „zählt nicht“ noch nicht kennt (dort zählt weiter jede Minute)."""
    return sorted(d.name for d in devices if (d.protocol_version or 0) > 0
                  and p.FEATURE_FREE_APPS not in (d.features or "").split(","))


def set_free(db: Session, child_id: int, keys: set[str]) -> None:
    rules = {r.key: r for r in db.scalars(select(ChildAppRule).where(ChildAppRule.child_id == child_id))}
    for key, rule in rules.items():
        rule.free = key in keys
    for key in keys - rules.keys():
        db.add(ChildAppRule(child_id=child_id, key=key, free=True))
    # Zeilen ohne jede Einstellung entfernen (Limits je Programm bleiben)
    db.execute(delete(ChildAppRule).where(ChildAppRule.child_id == child_id, ChildAppRule.free.is_(False),
                                          ChildAppRule.limit_minutes.is_(None)))


def allowed_keys(db: Session, child_id: int) -> list[str]:
    return sorted(db.scalars(select(ChildProgram.key).where(ChildProgram.child_id == child_id)))


def policy_programs(db: Session, child_id: int) -> list[str]:
    """Freigaben für die Policy: Steam gilt auf jeder Plattform, egal unter welchem Schlüssel es freigegeben wurde."""
    keys = set(allowed_keys(db, child_id))
    if any(p.is_steam_key(k) for k in keys):
        keys |= set(p.STEAM_KEYS)
    return sorted(keys)


def set_allowed(db: Session, child_id: int, keys: set[str]) -> None:
    current = set(allowed_keys(db, child_id))
    for key in current - keys:
        db.execute(delete(ChildProgram).where(ChildProgram.child_id == child_id, ChildProgram.key == key))
    for key in keys - current:
        db.add(ChildProgram(child_id=child_id, key=key))


# ---------- Eigene Programme ----------

MAX_CUSTOM_NAME = 64
# Einhängepunkte von Wechseldatenträgern unter Linux (udisks2); dort gilt eine Freigabe nach Pfad nie (Agent ab 0.48)
REMOVABLE_DIRS = ("/run/media/", "/media/")
_PATH_RE = re.compile(r"^/[A-Za-z0-9._+@/-]{1,500}$")
# Windows: Laufwerk + Pfad, keine Steuer- oder Shell-Sonderzeichen
_WIN_PATH_RE = re.compile(r"^[A-Za-z]:\\[^<>:\"/|?*\x00-\x1f]{1,500}$")


def custom_key(path: str) -> str:
    """Eingabe der Eltern -> App-Schlüssel ``exe:<pfad>``. Ohne ``/`` wird ``/usr/bin/<name>``
    angenommen (Arch: alle Programme dort); Windows-Pfade (``C:\\…\\prog.exe``) bleiben, wie sie sind.
    ``ValueError`` bei ungültiger Eingabe."""
    path = path.strip()
    if re.match(r"^[A-Za-z]:\\", path):
        if (not _WIN_PATH_RE.match(path) or ntpath.normpath(path) != path or path.endswith("\\")
                or not path.lower().endswith(".exe")):
            raise ValueError(_("Bitte einen absoluten Programmpfad angeben, z. B. /usr/bin/git oder "
                               "C:\\Programme\\App\\app.exe"))
        return "exe:" + path
    if path and "/" not in path:
        path = "/usr/bin/" + path
    if not _PATH_RE.match(path) or posixpath.normpath(path) != path or path.endswith("/"):
        raise ValueError(_("Bitte einen absoluten Programmpfad angeben, z. B. /usr/bin/git"))
    if path.startswith(REMOVABLE_DIRS):
        raise ValueError(_("Programme auf USB-Sticks und anderen Wechseldatenträgern lassen sich nicht freigeben."))
    return "exe:" + path


def custom_programs(db: Session, child_id: int) -> list[ChildCustomProgram]:
    return list(db.scalars(select(ChildCustomProgram).where(ChildCustomProgram.child_id == child_id)
                           .order_by(ChildCustomProgram.name)))


def add_custom(db: Session, child_id: int, path: str, name: str = "") -> ChildCustomProgram:
    """Eigenes Programm eintragen und gleich freigeben (vorhandener Eintrag wird aktualisiert)."""
    key = custom_key(path)
    name = (name.strip() or re.split(r"[/\\]", key)[-1])[:MAX_CUSTOM_NAME]
    entry = db.scalar(select(ChildCustomProgram).where(ChildCustomProgram.child_id == child_id,
                                                       ChildCustomProgram.key == key))
    if entry is None:
        entry = ChildCustomProgram(child_id=child_id, key=key, name=name)
        db.add(entry)
    else:
        entry.name = name
    set_allowed(db, child_id, set(allowed_keys(db, child_id)) | {key})
    return entry


def delete_custom(db: Session, child_id: int, custom_id: int) -> bool:
    """Eintrag löschen und Freigabe entziehen."""
    entry = db.get(ChildCustomProgram, custom_id)
    if entry is None or entry.child_id != child_id:
        return False
    db.execute(delete(ChildProgram).where(ChildProgram.child_id == child_id, ChildProgram.key == entry.key))
    db.delete(entry)
    return True


def blocked_log(db: Session, child_id: int, limit: int = LOG_LIMIT) -> list[BlockedEvent]:
    return list(db.scalars(select(BlockedEvent).where(BlockedEvent.child_id == child_id)
                           .order_by(BlockedEvent.at.desc(), BlockedEvent.id.desc()).limit(limit)))
