"""Vertrauensmodus (K13): Überziehung eines Kindes erkennen und die Eltern per Push informieren.

Der Agent meldet ab, schließt aber nichts mehr, solange die Notbremse nicht erreicht ist – der Server erkennt die
Überziehung aus den Nutzungsmeldungen aller Geräte (Bildschirmzeit, Spielzeit, Zeit je Programm-Limit) und meldet
sie je Kind, Tag und Grenze höchstens zweimal: beim Überschreiten und bei +60 min (``TrustNotice``).
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kidctl_common import protocol as p

from . import applimits, channels, push
from . import schedule as sch
from . import vacations as vac
from .i18n import _
from .models import Child, DayException, TrustNotice, UsageRecord
from .nintendo import switch_seconds

log = logging.getLogger("kidctl.trust")

SCREEN, GAMES = "screen", "games"
LEVEL2_SECONDS = 60 * 60
MAX_CAP = 480


def overruns(db: Session, child: Child, day: date) -> list[tuple[str, int]]:
    """(Grenze, Sekunden über der Grenze) für Bildschirmzeit, Spiele-Limit und Programm-Limits (auch ≤ 0)."""
    from .policy import day_status
    cal = vac.Calendar.load(db)
    st = day_status(db, child, day, cal)
    out = [(SCREEN, st.used_seconds - st.allowed_minutes * 60)]
    rule = cal.rule_for(child, day)
    if rule is not None and rule.game_minutes is not None:
        exc = db.scalar(select(DayException).where(DayException.child_id == child.id, DayException.day == day))
        limit = (rule.game_minutes + ((exc.extra_game_minutes or 0) if exc else 0)) * 60
        used = db.scalar(select(func.coalesce(func.sum(UsageRecord.game_seconds), 0)).where(
            UsageRecord.child_id == child.id, UsageRecord.day == day)) or 0
        used += switch_seconds(db, child.id, day)   # Nintendo Switch zählt ins Spiele-Limit
        out.append((GAMES, used - limit))
    out += [(r.key, r.used_seconds - r.minutes * 60) for r in applimits.limit_rows(db, child.id, day)]
    return out


def _texts(child_name: str, key: str, level: int, names: dict[str, str]):
    """(Titel, Text) als Funktionen – je Elternteil in dessen Sprache ausgewertet."""
    def what() -> str:
        if key == SCREEN:
            return _("die Bildschirmzeit")
        if key == GAMES:
            return _("die Spielzeit")
        return applimits.name_for(key, names)

    def title() -> str:
        if level >= 2:
            return _("{name} ist seit 1 Stunde über dem Limit").format(name=child_name)
        return _("{name} ist über dem Limit").format(name=child_name)

    def body() -> str:
        return _("Vertrauensmodus: {what} ist aufgebraucht. Sperren kannst du auf der Seite des Kindes.").format(
            what=what())
    return title, body


def check(db: Session, changed: set[tuple[int, date]]) -> int:
    """Nach Nutzungsmeldungen: neue Überziehungen von heute melden. Anzahl gesendeter Hinweise."""
    today = sch.today_local()
    sent = 0
    for child_id in sorted({c for c, d in changed if d == today}):
        child = db.get(Child, child_id)
        if child is None or not child.trust_mode:
            continue
        notices = {n.key: n for n in db.scalars(select(TrustNotice).where(
            TrustNotice.child_id == child_id, TrustNotice.day == today))}
        names = None
        for key, over in overruns(db, child, today):
            if over <= 0:
                continue
            level = 2 if over >= LEVEL2_SECONDS else 1
            notice = notices.get(key)
            if notice is not None and notice.level >= level:
                continue
            if notice is None:
                notice = TrustNotice(child_id=child_id, day=today, key=key[:512], level=level)
                db.add(notice)
            notice.level = level
            db.commit()
            if names is None:
                names = applimits._names(db, child_id, localized=False)
            title, body = _texts(child.name, key, level, names)
            push.notify_parents(title, body, url=f"/children/{child_id}", tag=f"trust-{child_id}-{key}"[:64],
                                family_id=child.family_id)
            channels.notify(child.family_id, "trust", f"/children/{child_id}")
            log.info("Vertrauensmodus: Kind %s über %s (Stufe %d)", child_id, key, level)
            sent += 1
    return sent


def old_devices(devices) -> list[str]:
    """Geräte, deren Agent den Vertrauensmodus noch nicht kennt (dort wird weiter abgemeldet)."""
    return sorted(d.name for d in devices if (d.protocol_version or 0) > 0
                  and p.FEATURE_TRUST not in (d.features or "").split(","))


def apply_settings(child: Child, enabled: bool, cap_raw: str) -> None:
    """Schalter und Notbremse (leer = keine) übernehmen; ``ScheduleError`` bei ungültiger Eingabe."""
    cap = sch.parse_minutes(cap_raw, _("Notbremse"), MAX_CAP) if cap_raw.strip() else None
    child.trust_mode = enabled
    child.trust_cap_minutes = cap

