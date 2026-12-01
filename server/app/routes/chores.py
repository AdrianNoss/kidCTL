"""Einstellungen → Aufgaben (K6): Aufgaben der Familie anlegen, ändern, entfernen (alle Eltern)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import chores
from ..db import get_db
from ..models import Chore, ParentSession
from ..security import csrf_protect

router = APIRouter()


async def _push(db: Session) -> None:
    from .pwa import _push_family
    await _push_family(db)


async def _form(request: Request) -> tuple[str, int, bool, int, set[int]]:
    form = await request.form()

    def num(key: str, default: int) -> int:
        raw = str(form.get(key, "")).strip()
        return int(raw) if raw.isdigit() else default
    child_ids = {int(k[6:]) for k in form if k.startswith("child_") and k[6:].isdigit()}
    return (str(form.get("name", "")), num("minutes", 0), bool(form.get("games")), num("per_day", 1), child_ids)


async def _save(request: Request, db: Session, sess: ParentSession, chore: Chore | None):
    name, minutes, games, per_day, child_ids = await _form(request)
    try:
        chores.save(db, chore, name, minutes, games, per_day, child_ids)
    except chores.ChoreError as e:
        db.rollback()
        from .pwa import _settings
        return _settings(request, db, sess, "familie", status_code=400, chore_error=str(e))
    db.commit()
    await _push(db)
    return RedirectResponse("/settings/familie?saved=chores#aufgaben", status_code=303)


def _get(db: Session, chore_id: int) -> Chore:
    chore = db.get(Chore, chore_id)
    if chore is None or chore.archived_at is not None:
        raise HTTPException(404)
    return chore


@router.post("/settings/chores")
async def chore_add(request: Request, sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    return await _save(request, db, sess, None)


@router.post("/settings/chores/{chore_id}")
async def chore_edit(chore_id: int, request: Request, sess: ParentSession = Depends(csrf_protect),
                     db: Session = Depends(get_db)):
    return await _save(request, db, sess, _get(db, chore_id))


@router.post("/settings/chores/{chore_id}/delete")
async def chore_delete(chore_id: int, sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    chores.archive(_get(db, chore_id))
    db.commit()
    await _push(db)
    return RedirectResponse("/settings/familie?saved=chores#aufgaben", status_code=303)
