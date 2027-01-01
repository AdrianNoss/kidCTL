"""Aufgaben → Zeit verdienen (K6, Spec „Aufgaben → Zeit verdienen“).

- Aufgaben gehören der Familie und werden Kindern zugewiesen; ``per_day`` = höchstens so oft je Tag und Kind,
  0 = einmalig (nach der Bestätigung archiviert).
- Das Kind meldet über die Tray-App (``chore_done``), Eltern bestätigen im Chat (Minuten anpassbar) oder lehnen ab.
- Zählung „N× pro Tag“: offene und bestätigte Meldungen am Tag der Meldung; abgelehnte zählen nicht.
- Gutschrift in die Tagesausnahme des Bestätigungstags, nach dem Ende der heute erlaubten Zeit des nächsten Tags.
  Obergrenze je Kind und Tag (``Child.chore_cap_minutes``) bezogen auf den Tag der Gutschrift.
- Offene Meldungen verfallen nach ``EXPIRE_DAYS`` Tagen.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from kidctl_common import protocol as p

from . import schedule as sch
from .chat import _existing, child_for_user, rate_limited
from .i18n import _
from .models import Child, Chore, ChoreChild, Message, utcnow

log = logging.getLogger("kidctl.chores")

MAX_CHORES = 50
MAX_MINUTES = 240
MAX_PER_DAY = 20
MAX_NAME = 100
EXPIRE_DAYS = 7
KIND = "chore_done"
DAY = 24 * 3600


class ChoreError(ValueError):
    pass


# ---------- Aufgaben verwalten ----------

def active(db: Session) -> list[Chore]:
    return list(db.scalars(select(Chore).where(Chore.archived_at.is_(None)).order_by(Chore.id)))


def for_child(db: Session, child_id: int) -> list[Chore]:
    return list(db.scalars(select(Chore).join(ChoreChild).where(
        ChoreChild.child_id == child_id, Chore.archived_at.is_(None)).order_by(Chore.id)))


def save(db: Session, chore: Chore | None, name: str, minutes: int, games: bool, per_day: int,
         child_ids: set[int]) -> Chore:
    """Aufgabe anlegen (``chore`` None) oder ändern. Prüft Werte, ``child_ids`` müssen Kinder der Familie sein.
    Kein Commit."""
    name = " ".join(name.split())[:MAX_NAME]
    if not name:
        raise ChoreError(_("Bitte einen Namen für die Aufgabe angeben."))
    if not 1 <= minutes <= MAX_MINUTES:
        raise ChoreError(_("Minuten bitte zwischen 1 und {max} angeben.").format(max=MAX_MINUTES))
    if not 0 <= per_day <= MAX_PER_DAY:
        raise ChoreError(_("Höchstens {max}× pro Tag.").format(max=MAX_PER_DAY))
    known = set(db.scalars(select(Child.id)))
    child_ids = child_ids & known
    if chore is None:
        if len(active(db)) >= MAX_CHORES:
            raise ChoreError(_("Höchstens {max} Aufgaben.").format(max=MAX_CHORES))
        chore = Chore(name=name, minutes=minutes, games=games, per_day=per_day)
        db.add(chore)
    else:
        chore.name, chore.minutes, chore.games, chore.per_day = name, minutes, games, per_day
    for a in list(chore.assignments):
        if a.child_id not in child_ids:
            chore.assignments.remove(a)
    for cid in sorted(child_ids - chore.child_ids):
        chore.assignments.append(ChoreChild(child_id=cid))
    return chore


def archive(chore: Chore) -> None:
    """Aufgabe entfernen: archiviert, damit Chat-Einträge ihren Bezug behalten. Kein Commit."""
    chore.archived_at = chore.archived_at or utcnow()


# ---------- Zählung, Obergrenze, Policy ----------

def used(db: Session, child_id: int, chore: Chore, day: date) -> int:
    """Offene und bestätigte Meldungen (einmalige Aufgaben: insgesamt, sonst am Tag ``day``)."""
    q = select(func.count()).select_from(Message).where(
        Message.kind == KIND, Message.child_id == child_id, Message.chore_id == chore.id,
        Message.status.in_(("pending", "approved")))
    if chore.per_day:
        q = q.where(Message.request_day == day)
    return db.scalar(q) or 0


def available(db: Session, child_id: int, chore: Chore, day: date) -> bool:
    return used(db, child_id, chore, day) < (chore.per_day or 1)


def earned(db: Session, child_id: int, day: date) -> int:
    """Durch Aufgaben gutgeschriebene Minuten für ``day``."""
    return db.scalar(select(func.coalesce(func.sum(Message.approved_minutes), 0)).where(
        Message.kind == KIND, Message.child_id == child_id, Message.status == "approved",
        Message.credit_day == day)) or 0


def earned_by_day(db: Session, child_id: int, since: date) -> dict[date, int]:
    return dict(db.execute(select(Message.credit_day, func.sum(Message.approved_minutes)).where(
        Message.kind == KIND, Message.child_id == child_id, Message.status == "approved",
        Message.credit_day >= since).group_by(Message.credit_day)).all())


def still_counting():
    """Bedingung: bestätigte Meldungen, die noch in „N× pro Tag“ oder die Tages-Obergrenze eingehen."""
    since = sch.today_local() - timedelta(days=EXPIRE_DAYS)
    return and_(Message.kind == KIND, Message.status == "approved",
                or_(Message.request_day >= since, Message.credit_day >= since))


def left_minutes(db: Session, child: Child, day: date) -> int | None:
    """An ``day`` noch verdienbar; ``None`` = keine Obergrenze."""
    if child.chore_cap_minutes is None:
        return None
    return max(0, child.chore_cap_minutes - earned(db, child.id, day))


def policy_fields(db: Session, child: Child, day: date) -> dict:
    """Felder der ``ChildPolicy`` für die Tray-App."""
    chores = for_child(db, child.id)
    if not chores:
        return {}
    return {"chores": [p.ChoreDef(id=c.id, name=c.name[:MAX_NAME], minutes=c.minutes, games=c.games,
                                  per_day=c.per_day, used=used(db, child.id, c, day)) for c in chores],
            "chore_day": day, "chore_left_minutes": left_minutes(db, child, day)}


def _seconds(t) -> int:
    return t.hour * 3600 + t.minute * 60 + t.second


def time_left_today(db: Session, child: Child, now: datetime) -> bool:
    """Bleibt heute noch erlaubte Zeit (Zeitfenster inkl. Fensterende der Tagesausnahme, ohne Sperrzeiten)?"""
    from .models import DayException
    from .vacations import Calendar
    day = now.date()
    rule = Calendar.load(db).rule_for(child, day)
    if rule is None:
        return False
    end = rule.window_end
    exc = db.scalar(select(DayException).where(DayException.child_id == child.id, DayException.day == day))
    if exc is not None and exc.window_end_override is not None:
        end = exc.window_end_override
    start_s, end_s = _seconds(rule.window_start), _seconds(end)
    if end_s == start_s:
        return False
    if end_s < start_s:
        end_s += DAY   # Fenster über Mitternacht
    now_s = _seconds(now.time())
    pos = max(start_s, now_s)
    for b in sorted(rule.block_list, key=lambda b: b.start):
        bs, be = _seconds(b.start), _seconds(b.end)
        if bs <= pos < be:
            pos = be
    return pos < end_s


def credit_day(db: Session, child: Child, now: datetime | None = None) -> date:
    """Tag der Gutschrift: heute, solange heute noch erlaubte Zeit bleibt, sonst morgen."""
    now = now or sch.now_local()
    return now.date() if time_left_today(db, child, now) else now.date() + timedelta(days=1)


# ---------- Meldung vom Agenten ----------

def receive(db: Session, device_id: int, msg: p.ChoreDone) -> tuple[p.Ack, Message | None]:
    """Meldung speichern. (Ack, neue Message oder None bei Duplikat/Fehler)."""
    dup = _existing(db, device_id, msg.client_msg_id)
    if dup is not None:
        return p.Ack(client_msg_id=msg.client_msg_id, ok=True, message_id=dup.id), None
    child = child_for_user(db, device_id, msg.username)
    if child is None:
        return p.Ack(client_msg_id=msg.client_msg_id, ok=False, error="user_not_mapped"), None
    today = sch.today_local()
    day = msg.day if today - timedelta(days=EXPIRE_DAYS) <= msg.day <= today else today
    chore = db.get(Chore, msg.chore_id)
    if chore is None or chore.archived_at is not None or child.id not in chore.child_ids \
            or not available(db, child.id, chore, day):
        return p.Ack(client_msg_id=msg.client_msg_id, ok=False, error="chore_unavailable"), None
    if rate_limited(db, child.id):
        return p.Ack(client_msg_id=msg.client_msg_id, ok=False, error=p.ACK_RATE_LIMITED), None
    m = Message(child_id=child.id, from_child=True, device_id=device_id, client_msg_id=msg.client_msg_id,
                kind=KIND, body=msg.note.strip()[:p.MAX_CHORE_NOTE], status="pending", request_day=day,
                requested_minutes=chore.minutes, chore_id=chore.id, chore_name=chore.name,
                chore_games=chore.games)
    db.add(m)
    db.commit()
    return p.Ack(client_msg_id=msg.client_msg_id, ok=True, message_id=m.id), m


# ---------- Entscheidung der Eltern ----------

def decide(db: Session, msg: Message, parent_id: int, approve: bool, minutes: int | None = None,
           now: datetime | None = None) -> None:
    """Bestätigen (Minuten ggf. angepasst) oder ablehnen. Atomar gegen gleichzeitige Entscheidungen; Commit hier."""
    if msg.kind != KIND:
        raise ChoreError(_("Keine Aufgaben-Meldung."))
    # Kindzeile sperren: zwei gleichzeitige Bestätigungen dürfen die Obergrenze nicht beide ausschöpfen
    child = db.get(Child, msg.child_id, with_for_update=True)
    values = {"status": "rejected", "decided_by": parent_id, "decided_at": utcnow()}
    credit, target = 0, None
    if approve:
        minutes = msg.requested_minutes if minutes is None else minutes
        if not 0 <= minutes <= MAX_MINUTES:
            raise ChoreError(_("Minuten bitte zwischen 0 und {max} angeben.").format(max=MAX_MINUTES))
        target = credit_day(db, child, now)
        left = left_minutes(db, child, target)
        credit = minutes if left is None else min(minutes, left)
        values.update(status="approved", approved_minutes=credit, credit_day=target, credit_capped=credit < minutes)
    res = db.execute(update(Message).where(Message.id == msg.id, Message.status == "pending").values(**values))
    if res.rowcount != 1:
        db.rollback()
        raise ChoreError(_("Die Meldung wurde bereits entschieden."))
    if credit:
        from .vacations import Calendar
        rule = Calendar.load(db).rule_for(child, target)
        games = credit if msg.chore_games and rule is not None and rule.game_minutes is not None else 0
        sch.add_credit(db, child, target, credit, None, games)
    chore = db.get(Chore, msg.chore_id) if msg.chore_id else None
    if approve and chore is not None and chore.per_day == 0:
        archive(chore)
    db.commit()
    db.refresh(msg)


# ---------- Verfall ----------

def expire(db: Session) -> list[Message]:
    """Offene Meldungen älter als ``EXPIRE_DAYS`` Tage verfallen. Gibt die geänderten Einträge zurück."""
    cutoff = utcnow() - timedelta(days=EXPIRE_DAYS)
    msgs = list(db.scalars(select(Message).where(Message.kind == KIND, Message.status == "pending",
                                                 Message.created_at < cutoff)))
    for m in msgs:
        m.status = "expired"
    db.commit()
    return msgs


async def expire_all() -> int:
    from . import chat, policy
    from .tenant import family_ids, family_session, platform_session
    with platform_session() as db:
        fams = family_ids(db)
    n = 0
    for fid in fams:
        with family_session(fid) as db:
            msgs = expire(db)
            for m in msgs:
                await chat.push_to_child(db, m)
            if msgs:
                await policy.push_policies(db, set().union(*(chat.device_ids_for_child(db, m.child_id) for m in msgs)))
            n += len(msgs)
    return n


async def run_forever() -> None:
    while True:
        try:
            n = await expire_all()
            if n:
                log.info("%d Aufgaben-Meldungen verfallen", n)
        except Exception:
            log.exception("Verfall der Aufgaben-Meldungen fehlgeschlagen")
        await asyncio.sleep(3600)
