"""„Jetzt sperren“: Kind sofort sperren (bis zur Freigabe oder für eine Dauer).

Familienpause: dieselbe Sperre für alle Kinder zugleich, in eigenen Feldern (``pause_*``) – Einzelsperren überstehen so
das Ende der Pause. Sind beide aktiv, gilt die strengere (ohne erlaubte Programme) bis zum späteren Ende."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .i18n import N_, _
from kidctl_common import protocol as p

from .config import settings
from .models import Child, utcnow

# Formularwert -> Anzeige
DURATIONS = {
    "": N_("bis zur Freigabe"),
    "30": N_("30 Minuten"),
    "60": N_("1 Stunde"),
    "120": N_("2 Stunden"),
    "tomorrow": N_("bis morgen (00:00 Uhr)"),
}


def until_for(choice: str, now: datetime | None = None) -> datetime | None:
    """Ende der Sperre (naiv, UTC wie alle Zeitstempel der DB); None = bis zur Freigabe."""
    if choice not in DURATIONS:
        raise ValueError(_("Ungültige Dauer"))
    now = now or utcnow()
    if choice == "":
        return None
    if choice == "tomorrow":
        tz = ZoneInfo(settings.timezone)
        local = now.replace(tzinfo=timezone.utc).astimezone(tz)
        midnight = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), tz)
        return midnight.astimezone(timezone.utc).replace(tzinfo=None)
    return now + timedelta(minutes=int(choice))


PAUSE_DURATIONS = {k: DURATIONS[k] for k in ("30", "60", "")}


def _running(active: bool, until: datetime | None, now: datetime | None) -> bool:
    return bool(active) and (until is None or (now or utcnow()) < until)


def is_single_locked(child: Child, now: datetime | None = None) -> bool:
    """Einzeln gesperrt („Jetzt sperren“)?"""
    return _running(child.locked, child.locked_until, now)


def is_paused(child: Child, now: datetime | None = None) -> bool:
    """Von der Familienpause erfasst?"""
    return _running(child.pause_active, child.pause_until, now)


def is_locked(child: Child, now: datetime | None = None) -> bool:
    """Gesperrt – einzeln oder durch die Familienpause."""
    return is_single_locked(child, now) or is_paused(child, now)


def lock_end(child: Child, now: datetime | None = None) -> datetime | None:
    """Ende der geltenden Sperre (das spätere von beiden); None = bis zur Freigabe bzw. nicht gesperrt."""
    ends = ([child.locked_until] if is_single_locked(child, now) else []) + (
        [child.pause_until] if is_paused(child, now) else [])
    return None if not ends or None in ends else max(ends)


def keeps_free_apps(child: Child, now: datetime | None = None) -> bool:
    """Laufen „Zählt nicht“-Programme während der Sperre weiter? Nur in der Pause, nie bei einer Einzelsperre."""
    return is_paused(child, now) and child.pause_free_apps and not is_single_locked(child, now)


def grace_minutes(child: Child) -> int:
    minutes = child.lock_grace_minutes if is_single_locked(child) or not is_paused(child) else child.pause_grace_minutes
    return 1 if minutes is None else minutes


MAX_GRACE_MINUTES = 120


def parse_grace(raw: str) -> int:
    """Vorwarnzeit in Minuten (0 = sofort abmelden)."""
    try:
        minutes = int(raw.strip() or "1")
    except ValueError:
        raise ValueError(_("Vorwarnzeit muss eine ganze Zahl sein")) from None
    if not 0 <= minutes <= MAX_GRACE_MINUTES:
        raise ValueError(_("Vorwarnzeit muss zwischen 0 und {max} Minuten liegen").format(max=MAX_GRACE_MINUTES))
    return minutes


def lock(child: Child, choice: str, grace_minutes: int = 1) -> None:
    child.locked, child.locked_until = True, until_for(choice)
    child.lock_grace_minutes = grace_minutes


def unlock(child: Child) -> None:
    """Kind freigeben: Einzelsperre und Familienpause (die anderen Kinder bleiben pausiert)."""
    child.locked, child.locked_until = False, None
    end_pause(child)


def pause(children: Iterable[Child], choice: str, grace_minutes: int = 1, free_apps: bool = False) -> None:
    if choice not in PAUSE_DURATIONS:
        raise ValueError(_("Ungültige Dauer"))
    until = until_for(choice)
    for child in children:
        child.pause_active, child.pause_until = True, until
        child.pause_grace_minutes, child.pause_free_apps = grace_minutes, free_apps


def end_pause(child: Child) -> None:
    child.pause_active, child.pause_until = False, None


def pause_old_devices(devices) -> list[str]:
    """Geräte, deren Agent erlaubte Programme in der Pause noch nicht kennt (dort wird ganz gesperrt)."""
    return sorted(d.name for d in devices if (d.protocol_version or 0) > 0
                  and p.FEATURE_PAUSE not in (d.features or "").split(","))
