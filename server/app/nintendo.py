"""Nintendo-Switch-Spielzeit (experimentell; Phase 1 lesen, Phase 2 Kontingent und Sperren).

- Inoffizielle Cloud-API der App „Nintendo Switch Parental Controls“ über ``pynintendoparental`` (wie die
  Home-Assistant-Integration ``nintendo_parental_controls``). Kann jederzeit brechen – in UI und Doku „experimentell“.
- **Einrichtung:** ``start_link`` erzeugt den Login-Link und merkt sich den PKCE-Verifier verschlüsselt (zwei Anfragen,
  auch über einen Neustart). Die Eltern kopieren den Link hinter „Diese Person auswählen“ (``npf…://auth#…``),
  ``complete_link`` tauscht ihn gegen das Session-Token. Das Token ist ein Vollzugriff auf das Nintendo-Konto:
  verschlüsselt mit dem Familienschlüssel, nie im Export, nie im Log.
- **Abruf:** ``run_forever`` fragt je verknüpfter Familie alle ``KIDCTL_NINTENDO_INTERVAL`` Sekunden ab. Nutzung,
  Limit und Restzeit gelten je Konsole; die Spielzeit je Spielerprofil landet in ``nintendo_usage`` beim zugeordneten
  Kind. Sie wird nur angezeigt und zählt nicht ins Kontingent.
- **Fehler:** Token ungültig → Status „reauth“, kein weiterer Abruf bis zur neuen Anmeldung. Netz-/API-Fehler →
  letzte Werte bleiben, Konsolen „stale“, nächster Versuch mit Backoff (bis 15 min wie in HA).
- **Phase 2 (spec.md „Nintendo Phase 2“):** Die Switch-Minuten zugeordneter Profile zählen ins Kontingent und ins
  Spiele-Limit des Kindes (``switch_seconds`` → ``UsageUpdate`` und ``policy.day_status``). Konsolen mit Schalter
  „steuern“ und genau einem Kind bekommen nach jedem Abruf Timer „täglich“, Tageslimit = heute auf der Konsole
  gespielt + Rest des Kindes und das Verhalten am Limit nach dem Modus des Kindes – geschrieben nur bei Abweichung.
  Beim Ausschalten bzw. Trennen werden die gesicherten Einstellungen wiederhergestellt (``backup``).
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schedule as sch
from .config import settings
from .i18n import N_
from .models import Child, NintendoConsole, NintendoLink, NintendoPlayer, NintendoUsage, utcnow

log = logging.getLogger("kidctl.nintendo")
# Die Bibliothek schreibt auf DEBUG ganze Tagesübersichten (Spiele, Nicknames) – nie mitschreiben
for _name in ("pynintendoparental", "pynintendoauth"):
    logging.getLogger(_name).setLevel(logging.WARNING)

LINK_PREFIX = "npf54789befb391a838://auth"
LINK_MAX = 4096
PENDING_MINUTES = 30        # so lange gilt ein erzeugter Login-Link
MAX_BACKOFF = 900           # Sekunden, wie retry_after in HA
TIMEOUT = 30                # Sekunden je Abruf
TICK = 15                   # Sekunden zwischen Prüfungen, welche Familie dran ist
PARALLEL = 4                # Familien gleichzeitig abrufen: eine langsame hält nicht alle auf
API_LANG = "de-DE"

OK, ERROR, REAUTH = "ok", "error", "reauth"

# Phase 2: Schreibfehler je Konsole (Text für Einstellungen und Geräteübersicht)
WRITE_ERRORS = {
    "extra_time": N_("In der Nintendo-App läuft gerade Bonuszeit – KidCTL kann das Limit erst danach ändern."),
    "rejected": N_("Nintendo hat die Änderung abgelehnt."),
}
WRITE_ERROR_OTHER = N_("Nintendo nicht erreichbar ({code}) – KidCTL versucht es beim nächsten Abruf wieder.")


def write_error_text(code: str) -> str:
    from .i18n import _
    return _(WRITE_ERRORS[code]) if code in WRITE_ERRORS else _(WRITE_ERROR_OTHER).format(code=code)


# Phase 2: Werte wie in der Nintendo-API (``DeviceTimerMode``/``RestrictionMode``)
DAILY = "DAILY"
FORCED, ALARM = "FORCED_TERMINATION", "ALARM"
STEER_MAX = 360             # höchstes Tageslimit, das Nintendo annimmt; darüber „kein Limit“


class LinkError(ValueError):
    """Eingefügter Link passt nicht oder Nintendo hat ihn abgelehnt (Text für die WebUI)."""


@dataclass
class PlayerData:
    key: str
    nickname: str = ""
    minutes: int | None = None
    apps: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class ConsoleData:
    key: str
    name: str = ""
    model: str = ""
    used_minutes: int | None = None
    limit_minutes: int | None = None
    remaining_minutes: int | None = None
    players: list[PlayerData] = field(default_factory=list)
    # Phase 2: gemeldete Einstellungen
    timer_mode: str = ""
    restriction_mode: str = ""
    daily_limit: int | None = None
    extra_active: bool = False


# ---------- Abbildung der Bibliothek auf kidCTL (rein, testbar) ----------

def _int(value) -> int | None:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


def snapshot(dev) -> ConsoleData:
    """Werte eines ``pynintendoparental.Device`` – fehlende Felder (neue Konsole) werden toleriert."""
    limit = _int(getattr(dev, "limit_time", None))
    unlimited = limit is None or limit < 0 or getattr(dev, "extra_playing_time", None) == -1
    has_today = bool(getattr(dev, "daily_summaries", None))
    players = []
    for p in getattr(dev, "players", None) or []:
        key = getattr(p, "player_id", None)
        if not key:
            continue
        apps = []
        for a in getattr(p, "apps", None) or []:
            name = getattr(getattr(a, "application", None), "name", None)
            minutes = _int(getattr(a, "playing_time", None))
            if name and minutes:
                apps.append((str(name)[:128], minutes))
        players.append(PlayerData(key=str(key), nickname=str(getattr(p, "nickname", "") or "")[:64],
                                  minutes=_int(getattr(p, "playing_time", None)) if has_today else None,
                                  apps=sorted(apps, key=lambda x: -x[1])))
    return ConsoleData(
        key=str(dev.device_id), name=str(getattr(dev, "name", "") or "")[:64],
        model=str(getattr(dev, "model", "") or "")[:16],
        used_minutes=_int(getattr(dev, "today_playing_time", None)) if has_today else None,
        limit_minutes=None if unlimited else limit,
        remaining_minutes=None if unlimited else _int(getattr(dev, "today_time_remaining", None)),
        players=players, **_settings_of(dev))


def _settings_of(dev) -> dict:
    """Timer-Modus, Verhalten am Limit und Limit „täglich“ aus den Kindersicherungs-Einstellungen der Konsole."""
    ptr = (getattr(dev, "parental_control_settings", None) or {}).get("playTimerRegulations") or {}
    if not isinstance(ptr, dict):
        ptr = {}
    ttp = (ptr.get("dailyRegulations") or {}).get("timeToPlayInOneDay") or {}
    limit = _int(ttp.get("limitTime")) if isinstance(ttp, dict) and ttp.get("enabled") else None
    return {"timer_mode": str(ptr.get("timerMode") or "")[:32],
            "restriction_mode": str(ptr.get("restrictionMode") or "")[:32],
            "daily_limit": limit if limit is not None and limit >= 0 else None,
            "extra_active": bool(getattr(dev, "extra_playing_time", None))}


# ---------- Speichern ----------

def store(db: Session, consoles: list[ConsoleData], failed: set[str], day: date,
          changed: set[int] | None = None) -> int:
    """Abgerufene Konsolen übernehmen; ``failed`` = Konsolen, deren Abruf scheiterte (letzter Wert bleibt, stale).
    ``changed`` sammelt Kinder, deren Switch-Minuten sich geändert haben. Rückgabe: Zahl neu gesehener Spielerprofile
    ohne Zuordnung (nur fürs Log)."""
    now, new_unmapped = utcnow(), 0
    known = {c.device_key: c for c in db.scalars(select(NintendoConsole))}
    for data in consoles:
        con = known.get(data.key)
        if con is None:
            con = NintendoConsole(device_key=data.key)
            db.add(con)
        con.name, con.model = data.name or con.name, data.model or con.model
        if data.key in failed:
            con.stale = True
            continue
        # „Stand“ = wann zuletzt neue Spielzeit kam. Das last_sync der Bibliothek taugt nicht: Es ist der Zeitpunkt,
        # an dem die Switch zuletzt die Kindersicherungs-Einstellungen übernommen hat, nicht die Spielzeit.
        if data.used_minutes is not None and (con.day != day or con.used_minutes != data.used_minutes):
            con.last_sync = now
        con.day, con.used_minutes = day, data.used_minutes
        con.limit_minutes, con.remaining_minutes = data.limit_minutes, data.remaining_minutes
        con.stale, con.updated_at = False, now
        con.timer_mode, con.restriction_mode = data.timer_mode, data.restriction_mode
        con.daily_limit, con.extra_active = data.daily_limit, data.extra_active
        db.flush()
        players = {p.player_key: p for p in con.players}
        for pd in data.players:
            pl = players.get(pd.key)
            if pl is None:
                pl = NintendoPlayer(console_id=con.id, player_key=pd.key)
                con.players.append(pl)
                new_unmapped += 1
            pl.nickname = pd.nickname or pl.nickname
            db.flush()
            if pd.minutes is None:
                continue
            rec = db.scalar(select(NintendoUsage).where(NintendoUsage.player_id == pl.id, NintendoUsage.day == day))
            if rec is None:
                rec = NintendoUsage(player_id=pl.id, day=day)
                db.add(rec)
            if changed is not None and pl.child_id and (rec.minutes != pd.minutes or rec.child_id != pl.child_id):
                changed.add(pl.child_id)
            rec.child_id, rec.minutes = pl.child_id, pd.minutes
            rec.apps, rec.updated_at = json.dumps(pd.apps, ensure_ascii=False), now
    for key, con in known.items():
        if key in failed:
            con.stale = True
    return new_unmapped


def mark_stale(db: Session) -> None:
    for con in db.scalars(select(NintendoConsole)):
        con.stale = True


def assign(db: Session, player_id: int, child_id: int | None) -> None:
    """Spielerprofil einem Kind zuordnen (``None`` = keinem); die Spielzeit von heute zieht mit um."""
    pl = db.get(NintendoPlayer, player_id)
    if pl is None:
        raise LookupError(player_id)
    if child_id is not None and db.get(Child, child_id) is None:
        raise LookupError(child_id)
    pl.child_id = child_id
    for rec in db.scalars(select(NintendoUsage).where(NintendoUsage.player_id == pl.id,
                                                      NintendoUsage.day == sch.today_local())):
        rec.child_id = child_id
    con = pl.console
    if con.control and len(children_of(con)) != 1:   # geteilt oder ohne Kind → nicht mehr steuern, zurücksetzen
        con.control = False


def unlink(db: Session) -> None:
    """Verknüpfung trennen: Token, Konsolen und Profile weg; die Spielzeit je Kind bleibt für die Statistik."""
    for model in (NintendoConsole, NintendoLink):
        for row in db.scalars(select(model)):
            db.delete(row)
    _clients.pop(_family(db), None)
    _devices.pop(_family(db), None)


def _family(db: Session) -> int | None:
    from .tenant import family_of
    return family_of(db)


# ---------- Phase 2: Zählen ----------

def children_of(con: NintendoConsole) -> set[int]:
    """Kinder, denen Profile dieser Konsole zugeordnet sind (nicht zugeordnete Profile zählen nicht)."""
    return {p.child_id for p in con.players if p.child_id is not None}


def switch_seconds(db: Session, child_id: int, day: date) -> int:
    """Switch-Spielzeit des Kindes an ``day`` (alle zugeordneten Profile); 0 bei ausgeschaltetem Feature."""
    if not settings.nintendo:
        return 0
    from sqlalchemy import func
    minutes = db.scalar(select(func.coalesce(func.sum(NintendoUsage.minutes), 0)).where(
        NintendoUsage.child_id == child_id, NintendoUsage.day == day)) or 0
    return int(minutes) * 60


def switch_by_day(db: Session, child_id: int, first: date, last: date) -> dict[date, int]:
    """Switch-Spielzeit in Sekunden je Tag (für das Zeitkonto)."""
    if not settings.nintendo:
        return {}
    from sqlalchemy import func
    return {d: int(m) * 60 for d, m in db.execute(
        select(NintendoUsage.day, func.sum(NintendoUsage.minutes)).where(
            NintendoUsage.child_id == child_id, NintendoUsage.day >= first, NintendoUsage.day <= last)
        .group_by(NintendoUsage.day)).all()}


# ---------- Phase 2: Steuern ----------

DAY_SECONDS = 24 * 3600


def _sec(t: time) -> int:
    return t.hour * 3600 + t.minute * 60 + t.second


def _frame(db: Session, cal, child: Child, day: date):
    """(Beginn, Ende, Sperrzeiten) des Rahmens von ``day`` in Sekunden ab 00:00; Ende über Mitternacht > 24 h."""
    from .models import DayException
    rule = cal.rule_for(child, day)
    if rule is None:
        return None
    exc = db.scalar(select(DayException).where(DayException.child_id == child.id, DayException.day == day))
    end = exc.window_end_override if exc and exc.window_end_override else rule.window_end
    start, stop = _sec(rule.window_start), _sec(end)
    if start == stop:
        return None
    return start, stop if stop > start else stop + DAY_SECONDS, rule.block_list


def window_open(db: Session, cal, child: Child, now_local: datetime) -> bool:
    """Liegt ``now_local`` im erlaubten Zeitfenster (inkl. Rest des Vortags über Mitternacht, ohne Sperrzeiten)?
    Gleiche Regeln wie der Agent (``kidctl_agent.rules``); ohne Regel ist nichts erlaubt."""
    day, now_s = now_local.date(), _sec(now_local.time())
    prev = _frame(db, cal, child, day - timedelta(days=1))
    if prev and prev[1] > DAY_SECONDS and now_s < prev[1] - DAY_SECONDS:
        return True
    frame = _frame(db, cal, child, day)
    if not frame or not frame[0] <= now_s < frame[1]:
        return False
    return not any(_sec(b.start) <= now_s < _sec(b.end) for b in frame[2] if b.start < b.end)


def rest_minutes(db: Session, child: Child, now_local: datetime | None = None) -> int:
    """Rest des Kindes jetzt: kleinerer Rest aus Kontingent und Spiele-Limit (Gutschriften, Zeitkonto, Aufgaben und
    Switch-Zeit eingerechnet); 0 bei Sperre oder außerhalb des Zeitfensters."""
    from sqlalchemy import func

    from . import lock as lk
    from . import vacations as vac
    from .models import DayException, UsageRecord
    from .policy import day_status
    now_local = now_local or sch.now_local()
    if lk.is_locked(child):
        return 0
    cal = vac.Calendar.load(db)
    if not window_open(db, cal, child, now_local):
        return 0
    day = now_local.date()
    rest = day_status(db, child, day, cal).remaining_minutes
    rule = cal.rule_for(child, day)
    if rule is not None and rule.game_minutes is not None:
        exc = db.scalar(select(DayException).where(DayException.child_id == child.id, DayException.day == day))
        limit = rule.game_minutes + ((exc.extra_game_minutes or 0) if exc else 0)
        used = (db.scalar(select(func.coalesce(func.sum(UsageRecord.game_seconds), 0)).where(
            UsageRecord.child_id == child.id, UsageRecord.day == day)) or 0) + switch_seconds(db, child.id, day)
        rest = min(rest, max(0, limit - used // 60))
    return rest


def target(con: NintendoConsole, child: Child, rest: int | None) -> dict:
    """Sollwerte der Konsole; ``rest`` None = ohne Limit (Familie pausiert)."""
    limit = None if rest is None else (con.used_minutes or 0) + rest
    return {"timer_mode": DAILY, "daily_limit": None if limit is None or limit > STEER_MAX else limit,
            "restriction_mode": ALARM if child.trust_mode else FORCED}


def current(con: NintendoConsole) -> dict:
    return {"timer_mode": con.timer_mode, "daily_limit": con.daily_limit, "restriction_mode": con.restriction_mode}


def steer_ops(con: NintendoConsole, want: dict) -> list[tuple[str, object]]:
    """Schreibschritte zum Sollwert, nur für abweichende Werte (Timer zuerst: das Limit gilt dann für „täglich“)."""
    cur = current(con)
    return [(k, want[k]) for k in ("timer_mode", "daily_limit", "restriction_mode") if cur[k] != want[k]]


def restore_ops(con: NintendoConsole) -> list[tuple[str, object]]:
    """Schreibschritte zurück zur Sicherung. Das Limit „täglich“ lässt sich nur im Timer-Modus „täglich“ setzen."""
    old, cur = json.loads(con.backup or "{}"), current(con)
    ops: list[tuple[str, object]] = []
    mode = cur["timer_mode"]
    if old.get("daily_limit") != cur["daily_limit"]:
        if mode != DAILY:
            ops.append(("timer_mode", DAILY))
            mode = DAILY
        ops.append(("daily_limit", old.get("daily_limit")))
    if old.get("timer_mode") and old["timer_mode"] != mode:
        ops.append(("timer_mode", old["timer_mode"]))
    if old.get("restriction_mode") and old["restriction_mode"] != cur["restriction_mode"]:
        ops.append(("restriction_mode", old["restriction_mode"]))
    return ops


def plan_writes(db: Session) -> list[tuple[int, str, list[tuple[str, object]], bool]]:
    """(Konsole, device_id, Schritte, Wiederherstellung?) für alle Konsolen der Familie nach einem Abruf."""
    from .models import Family
    family = db.get(Family, _family(db))
    paused = family is not None and family.paused_at is not None
    today, now = sch.today_local(), sch.now_local()
    jobs = []
    for con in db.scalars(select(NintendoConsole).order_by(NintendoConsole.id)):
        if con.stale or not con.timer_mode:
            continue
        if con.control:
            kids = children_of(con)
            if len(kids) != 1 or con.day != today or con.used_minutes is None:
                continue
            child = db.get(Child, next(iter(kids)))
            ops = steer_ops(con, target(con, child, None if paused else rest_minutes(db, child, now)))
            restore = False
        elif con.backup:
            ops, restore = restore_ops(con), True
            if not ops:
                con.backup, con.write_error = None, ""
                continue
        else:
            continue
        if not ops:
            con.write_error = ""
            continue
        if con.extra_active:   # Bonuszeit aus der Nintendo-App: die Bibliothek lässt dann nichts ändern
            con.write_error = "extra_time"
            continue
        jobs.append((con.id, con.device_key, ops, restore))
    return jobs


async def _write(dev, ops: list[tuple[str, object]]) -> None:
    """Schritte auf eine Konsole schreiben (``pynintendoparental.Device``)."""
    from pynintendoparental.enum import DeviceTimerMode, RestrictionMode
    for key, value in ops:
        if key == "timer_mode":
            await dev.set_timer_mode(DeviceTimerMode(value))
        elif key == "daily_limit":
            await dev.update_max_daily_playtime(-1 if value is None else int(value))
        elif key == "restriction_mode":
            await dev.set_restriction_mode(RestrictionMode[value])


def _write_error(e: Exception) -> str:
    from pynintendoparental.exceptions import ExtraPlayingTimeActiveError
    if isinstance(e, ExtraPlayingTimeActiveError):
        return "extra_time"
    if isinstance(e, (KeyError, ValueError)):
        return "rejected"
    return _error_code(e)


def enable_control(db: Session, console_id: int) -> None:
    """Schalter an: Einstellungen von jetzt sichern. Nur bei bekannten Einstellungen und genau einem Kind."""
    con = db.get(NintendoConsole, console_id)
    if con is None:
        raise LookupError(console_id)
    if len(children_of(con)) != 1 or not con.timer_mode:
        raise ValueError("not_controllable")
    if not con.control:
        if not con.backup:   # eine noch offene Wiederherstellung behält die ursprüngliche Sicherung
            con.backup = json.dumps(current(con))
        con.control, con.write_error = True, ""


def disable_control(db: Session, console_id: int) -> None:
    """Schalter aus: die Sicherung bleibt, bis der nächste Abruf sie zurückgeschrieben hat."""
    con = db.get(NintendoConsole, console_id)
    if con is None:
        raise LookupError(console_id)
    con.control = False


def pending_restore(db: Session) -> bool:
    return db.scalar(select(NintendoConsole.id).where(NintendoConsole.backup.is_not(None),
                                                      NintendoConsole.control.is_(False)).limit(1)) is not None


# ---------- Einrichtung ----------

def consoles(db: Session) -> list[NintendoConsole]:
    """Switch-Konsolen der Familie für die Geräteübersicht (nur solange eine Verbindung besteht)."""
    row = link(db)
    if not row or not row.session_token:
        return []
    return list(db.scalars(select(NintendoConsole).order_by(NintendoConsole.id)))


def link(db: Session) -> NintendoLink | None:
    return db.scalar(select(NintendoLink))


def pending_url(row: NintendoLink | None) -> str | None:
    if row and row.pending_url and row.pending_at and utcnow() - row.pending_at < timedelta(minutes=PENDING_MINUTES):
        return row.pending_url
    return None


async def start_link(db: Session) -> str:
    """Neuen Login-Link erzeugen (lokal, ohne Netz) und Verifier merken."""
    import aiohttp
    from pynintendoparental import Authenticator
    async with aiohttp.ClientSession() as session:
        auth = Authenticator(client_session=session)
    row = link(db) or NintendoLink()
    db.add(row)
    # Der Verifier ist in der Bibliothek nur ein Attribut des Objekts; wir brauchen ihn in der nächsten Anfrage
    row.pending_verifier, row.pending_url, row.pending_at = auth._auth_code_verifier, auth.login_url, utcnow()
    return auth.login_url


async def complete_link(db: Session, pasted: str) -> None:
    """Kopierten Link gegen das Session-Token tauschen und speichern; Abruf startet sofort."""
    import aiohttp
    from pynintendoauth.exceptions import HttpException
    from pynintendoparental import Authenticator
    pasted = (pasted or "").strip()
    row = link(db)
    if row is None or pending_url(row) is None or not row.pending_verifier:
        raise LinkError("expired")
    if len(pasted) > LINK_MAX or not pasted.startswith(LINK_PREFIX) or "session_token_code=" not in pasted:
        raise LinkError("format")
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as session:
            auth = Authenticator(client_session=session)
            auth._auth_code_verifier = row.pending_verifier
            await auth.async_complete_login(pasted)
    except (ValueError, KeyError, HttpException) as e:
        log.info("Nintendo: Anmeldung abgelehnt (%s)", type(e).__name__)
        raise LinkError("rejected") from e
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        log.warning("Nintendo: Anmeldung nicht erreichbar (%s)", type(e).__name__)
        raise LinkError("network") from e
    if not auth.session_token:
        raise LinkError("rejected")
    row.session_token = auth.session_token
    row.pending_verifier = row.pending_url = row.pending_at = None
    row.status, row.error, row.failures, row.next_poll_at = OK, "", 0, utcnow()
    _clients.pop(_family(db), None)


# ---------- Abruf ----------

# Je Familie ein angemeldeter Client samt HTTP-Sitzung (Access-Token wird nur bei Ablauf erneuert, wie in HA)
_clients: dict[int, tuple[str, object, object]] = {}
# Konsolen-Objekte des letzten Abrufs je Familie (zum Schreiben, Phase 2)
_devices: dict[int, dict[str, object]] = {}
# Abruf und Schreiben je Familie nie parallel (Hintergrund-Takt und Einstellungen)
_locks: dict[int, asyncio.Lock] = {}


async def _fetch(family_id: int, token: str, session) -> tuple[list[ConsoleData], set[str]]:
    from pynintendoparental import Authenticator, NintendoParental
    cached = _clients.get(family_id)
    if cached is None or cached[0] != token or cached[2].closed:   # „sofort abrufen“ schließt seine Sitzung
        auth = Authenticator(session_token=token, client_session=session)
        await auth.async_complete_login(use_session_token=True)
        cached = _clients[family_id] = (token, NintendoParental(auth, settings.timezone, API_LANG), session)
    api = cached[1]
    devices = await api.discover_devices()
    failed: set[str] = set()
    for dev in devices.values():
        try:
            await dev.update(monthly_summary=False)
        except _auth_errors():
            raise
        except Exception as e:   # eine Konsole mit Fehler darf die anderen nicht aufhalten
            log.warning("Nintendo: Konsole nicht abrufbar (%s)", type(e).__name__)
            failed.add(dev.device_id)
    _devices[family_id] = dict(devices)
    return [snapshot(d) for d in devices.values()], failed


def _auth_errors() -> tuple[type, ...]:
    from pynintendoauth.exceptions import InvalidOAuthConfigurationException, InvalidSessionTokenException
    return InvalidSessionTokenException, InvalidOAuthConfigurationException


def _error_code(e: Exception) -> str:
    from pynintendoauth.exceptions import HttpException
    from pynintendoparental.exceptions import NoDevicesFoundException
    if isinstance(e, NoDevicesFoundException):
        return "no_devices"
    if isinstance(e, HttpException):
        return "update_required" if e.error_code == "update_required" else f"http_{e.status_code}"[:32]
    return "network"


def backoff(failures: int) -> int:
    return min(settings.nintendo_interval * 2 ** max(failures - 1, 0), MAX_BACKOFF)


async def poll_family(family_id: int, session) -> str:
    """Eine Familie abrufen, speichern, Konsolen steuern bzw. zurücksetzen; Rückgabe: neuer Status."""
    async with _locks.setdefault(family_id, asyncio.Lock()):
        return await _poll_family(family_id, session)


async def _poll_family(family_id: int, session) -> str:
    from .tenant import family_session
    with family_session(family_id) as db:
        row = link(db)
        token = row.session_token if row else None
    if not token:
        return ""
    try:
        consoles, failed = await _fetch(family_id, token, session)
        error = None
    except _auth_errors():
        _clients.pop(family_id, None)
        error = REAUTH
    except Exception as e:
        _clients.pop(family_id, None)
        error = _error_code(e)
        log.warning("Nintendo: Abruf für Familie %d fehlgeschlagen (%s, %s)", family_id, error, type(e).__name__)
    with family_session(family_id) as db:
        row = link(db)
        if row is None or row.session_token != token:   # inzwischen getrennt oder neu angemeldet
            return ""
        now = utcnow()
        if error == REAUTH:
            log.info("Nintendo: Familie %d muss sich neu anmelden", family_id)
            row.status, row.error, row.next_poll_at = REAUTH, "", None
            mark_stale(db)
        elif error:
            row.failures += 1
            row.status, row.error = ERROR, error
            row.next_poll_at = now + timedelta(seconds=backoff(row.failures))
            mark_stale(db)
        else:
            changed: set[int] = set()
            new = store(db, consoles, failed, sch.today_local(), changed)
            if new:
                log.info("Nintendo: Familie %d – %d neue Spielerprofile ohne Zuordnung", family_id, new)
            row.status, row.error, row.failures, row.last_ok_at = OK, "", 0, now
            row.next_poll_at = now + timedelta(seconds=settings.nintendo_interval)
        status = row.status
        db.commit()
        if error:
            return status
        await push_usage(db, changed)
        jobs = plan_writes(db)
        db.commit()
    if jobs and await _run_jobs(family_id, jobs) == REAUTH:
        return REAUTH
    return status


async def push_usage(db: Session, child_ids: set[int]) -> None:
    """Neue Switch-Minuten an die online-Geräte der Kinder (zählen dort ins Kontingent)."""
    if not child_ids:
        return
    from . import policy
    today = sch.today_local()
    await policy.push_usage_updates(db, {(c, today) for c in child_ids}, source_device=None)


async def _run_jobs(family_id: int, jobs: list) -> str:
    """Schreibschritte ausführen und Ergebnis je Konsole speichern. Ein Auth-Fehler → „reauth“ wie beim Abruf."""
    from .tenant import family_session
    devices = _devices.get(family_id, {})
    results: dict[int, tuple[str, list, bool]] = {}
    reauth = False
    for con_id, key, ops, restore in jobs:
        dev = devices.get(key)
        if dev is None:
            continue
        try:
            await _write(dev, ops)
            results[con_id] = ("", ops, restore)
        except _auth_errors():
            reauth = True
            break
        except Exception as e:
            code = _write_error(e)
            log.warning("Nintendo: Schreiben auf Konsole fehlgeschlagen (%s, %s)", code, type(e).__name__)
            results[con_id] = (code, [], restore)
    with family_session(family_id) as db:
        for con_id, (code, ops, restore) in results.items():
            con = db.get(NintendoConsole, con_id)
            if con is None:
                continue
            con.write_error = code
            for k, v in ops:   # geschrieben = jetzt der Stand der Konsole (nächster Abruf bestätigt)
                setattr(con, k, v)
            if restore and not code and not con.control:
                con.backup = None
        if reauth:
            _clients.pop(family_id, None)
            row = link(db)
            if row is not None:
                row.status, row.error, row.next_poll_at = REAUTH, "", None
        db.commit()
    return REAUTH if reauth else OK


async def poll_now(family_id: int) -> str:
    """Sofort abrufen und steuern (nach Änderungen in den Einstellungen)."""
    import aiohttp
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as session:
        return await poll_family(family_id, session)


def due_families() -> list[int]:
    from .tenant import platform_session
    with platform_session() as db:
        return list(db.scalars(select(NintendoLink.family_id).where(
            NintendoLink.session_token.is_not(None), NintendoLink.status != REAUTH,
            NintendoLink.next_poll_at <= utcnow()).order_by(NintendoLink.next_poll_at)))


async def _poll_due(session) -> None:
    limit = asyncio.Semaphore(PARALLEL)

    async def one(family_id: int) -> None:
        async with limit:
            try:
                await poll_family(family_id, session)
            except Exception:
                log.exception("Nintendo-Abruf für Familie %d fehlgeschlagen", family_id)
    await asyncio.gather(*(one(f) for f in due_families()))


async def run_forever() -> None:
    if not settings.nintendo:
        return
    import aiohttp
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as session:
        while True:
            try:
                await _poll_due(session)
            except Exception:
                log.exception("Nintendo-Abruf fehlgeschlagen")
            await asyncio.sleep(TICK)


# ---------- Anzeige ----------

@dataclass
class ChildCard:
    console: NintendoConsole
    player: NintendoPlayer
    minutes: int | None
    apps: list


def for_child(db: Session, child_id: int) -> list[ChildCard]:
    """Heute-Tab: zugeordnete Profile mit dem Stand ihrer Konsole."""
    today = sch.today_local()
    cards = []
    for pl in db.scalars(select(NintendoPlayer).where(NintendoPlayer.child_id == child_id).order_by(NintendoPlayer.id)):
        rec = db.scalar(select(NintendoUsage).where(NintendoUsage.player_id == pl.id, NintendoUsage.day == today))
        cards.append(ChildCard(console=pl.console, player=pl, minutes=rec.minutes if rec else None,
                               apps=json.loads(rec.apps) if rec and rec.apps else []))
    return cards


def daily(db: Session, child_id: int, days: int) -> list[tuple[date, int]]:
    """Statistik: Switch-Minuten des Kindes je Tag (alle Profile), älteste zuerst."""
    from sqlalchemy import func
    today = sch.today_local()
    start = today - timedelta(days=days - 1)
    used = dict(db.execute(select(NintendoUsage.day, func.sum(NintendoUsage.minutes)).where(
        NintendoUsage.child_id == child_id, NintendoUsage.day >= start).group_by(NintendoUsage.day)).all())
    return [(start + timedelta(days=i), int(used.get(start + timedelta(days=i), 0))) for i in range(days)]


def has_data(db: Session, child_id: int) -> bool:
    return db.scalar(select(NintendoPlayer.id).where(NintendoPlayer.child_id == child_id).limit(1)) is not None \
        or db.scalar(select(NintendoUsage.id).where(NintendoUsage.child_id == child_id).limit(1)) is not None
