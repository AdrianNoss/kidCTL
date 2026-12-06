"""Einstellungen → Benachrichtigungen → Weitere Kanäle (ntfy, Matrix, Webhook) – je Elternteil, ohne JavaScript."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import channels
from ..config import settings
from ..db import get_db
from ..i18n import _
from ..models import NotifyChannel, ParentSession
from ..security import csrf_protect

router = APIRouter()
TAB = "/settings/benachrichtigungen"


def _own(db: Session, sess: ParentSession, channel_id: int) -> NotifyChannel:
    """Nur eigene Kanäle; fremde (auch anderer Eltern derselben Familie) wie nicht vorhanden."""
    if not settings.channels:
        raise HTTPException(404)
    ch = db.get(NotifyChannel, channel_id)
    if ch is None or ch.parent_id != sess.parent_id:
        raise HTTPException(404)
    return ch


def _form(form) -> dict:
    return {k: v for k, v in form.items() if isinstance(v, str)}


def _error(request: Request, db: Session, sess, message: str, form: dict, kind: str, edit: int | None = None):
    from .pwa import _settings
    db.rollback()
    return _settings(request, db, sess, "benachrichtigungen", 400, channel_error=message, channel_form=form,
                     channel_new=None if edit else kind, channel_edit=edit)


@router.post("/settings/channels")
async def channel_create(request: Request, sess: ParentSession = Depends(csrf_protect),
                         db: Session = Depends(get_db)):
    if not settings.channels:
        raise HTTPException(404)
    form = _form(await request.form())
    kind = form.get("kind", "")
    if kind not in channels.KINDS:
        raise HTTPException(400)
    count = db.scalar(select(func.count()).select_from(NotifyChannel)
                      .where(NotifyChannel.parent_id == sess.parent_id))
    if count >= channels.MAX_PER_PARENT:
        return _error(request, db, sess, _("Höchstens {n} Kanäle je Elternteil.").format(n=channels.MAX_PER_PARENT),
                      form, kind)
    try:
        cfg, groups = channels.parse_form(kind, form)
    except ValueError as e:
        return _error(request, db, sess, str(e), form, kind)
    ch = NotifyChannel(parent_id=sess.parent_id, kind=kind, label=(form.get("label") or "").strip()[:64],
                       config=json.dumps(cfg), groups=groups)
    db.add(ch)
    db.commit()
    return RedirectResponse(f"{TAB}?saved=channel#kanal-{ch.id}", status_code=303)


@router.post("/settings/channels/{channel_id}")
async def channel_update(channel_id: int, request: Request, sess: ParentSession = Depends(csrf_protect),
                         db: Session = Depends(get_db)):
    ch = _own(db, sess, channel_id)
    form = _form(await request.form())
    try:
        cfg, groups = channels.parse_form(ch.kind, form, json.loads(ch.config or "{}"))
    except ValueError as e:
        return _error(request, db, sess, str(e), form, ch.kind, edit=ch.id)
    ch.label, ch.config, ch.groups = (form.get("label") or "").strip()[:64], json.dumps(cfg), groups
    channels.reactivate(ch)     # geänderte Daten: Status zurücksetzen
    db.commit()
    return RedirectResponse(f"{TAB}?saved=channel#kanal-{ch.id}", status_code=303)


@router.post("/settings/channels/{channel_id}/delete")
def channel_delete(channel_id: int, sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    db.delete(_own(db, sess, channel_id))
    db.commit()
    return RedirectResponse(f"{TAB}?saved=channel_deleted#kanaele", status_code=303)


@router.post("/settings/channels/{channel_id}/enable")
def channel_enable(channel_id: int, sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    channels.reactivate(_own(db, sess, channel_id))
    db.commit()
    return RedirectResponse(f"{TAB}?saved=channel_enabled#kanal-{channel_id}", status_code=303)


@router.post("/settings/channels/{channel_id}/test")
async def channel_test(channel_id: int, sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    ch = _own(db, sess, channel_id)
    error = await asyncio.to_thread(channels.send_test, db, ch)
    db.commit()
    return RedirectResponse(f"{TAB}?tested={channel_id}&result={error or 'ok'}#kanal-{channel_id}",
                            status_code=303)
