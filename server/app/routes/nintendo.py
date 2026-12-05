"""Einstellungen → Nintendo Switch (experimentell): verknüpfen, Profile zuordnen, trennen (alle Eltern)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import nintendo
from ..config import settings
from ..db import get_db
from ..i18n import N_
from ..models import NintendoPlayer, ParentSession, utcnow
from ..security import csrf_protect

router = APIRouter()

ERRORS = {
    "expired": N_("Der Login-Link ist abgelaufen. Bitte einen neuen Link erzeugen."),
    "format": N_("Das ist nicht der kopierte Link. Er beginnt mit npf54789befb391a838://auth – bitte den Link hinter „Diese Person auswählen“ kopieren, nicht die Adresse der Seite."),
    "rejected": N_("Nintendo hat die Anmeldung abgelehnt. Der Link gilt nur kurz und nur einmal – bitte einen neuen Link erzeugen und von vorn beginnen."),
    "network": N_("Nintendo ist gerade nicht erreichbar. Bitte später erneut versuchen."),
    "not_controllable": N_("Diese Konsole lässt sich nicht steuern: Ihre Profile müssen genau einem Kind zugeordnet sein, und die Konsole muss schon einmal abgerufen worden sein."),
    "restore_failed": N_("Die Einstellungen der Switch ließen sich nicht zurücksetzen. Die Verbindung bleibt bestehen; bitte später erneut trennen."),
}


def _enabled() -> None:
    if not settings.nintendo:
        raise HTTPException(404)


def _back(saved: str = "nintendo") -> RedirectResponse:
    return RedirectResponse(f"/settings/familie?saved={saved}#nintendo", status_code=303)


def _error(request: Request, db: Session, sess: ParentSession, code: str):
    from ..i18n import _
    from .pwa import _settings
    return _settings(request, db, sess, "familie", status_code=400, nintendo_error=_(ERRORS[code]))


@router.post("/settings/nintendo/start", dependencies=[Depends(_enabled)])
async def nintendo_start(sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    await nintendo.start_link(db)
    db.commit()
    return RedirectResponse("/settings/familie#nintendo", status_code=303)


@router.post("/settings/nintendo/link", dependencies=[Depends(_enabled)])
async def nintendo_link(request: Request, url: str = Form(""), sess: ParentSession = Depends(csrf_protect),
                        db: Session = Depends(get_db)):
    try:
        await nintendo.complete_link(db, url)
    except nintendo.LinkError as e:
        db.rollback()
        return _error(request, db, sess, str(e))
    db.commit()
    return _back("nintendo_linked")


def _poll_soon(db: Session) -> None:
    """Nächster Hintergrund-Abruf sofort (Steuern bzw. Zurücksetzen innerhalb weniger Sekunden)."""
    row = nintendo.link(db)
    if row is not None and row.session_token and row.status != nintendo.REAUTH:
        row.next_poll_at = utcnow()


@router.post("/settings/nintendo/assign", dependencies=[Depends(_enabled)])
async def nintendo_assign(player_id: int = Form(...), child_id: str = Form(""),
                          sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    player = db.get(NintendoPlayer, player_id)
    old = player.child_id if player is not None else None
    try:
        nintendo.assign(db, player_id, int(child_id) if child_id.strip() else None)
    except (LookupError, ValueError):
        raise HTTPException(404)
    _poll_soon(db)
    db.commit()
    await nintendo.push_usage(db, {c for c in (old, player.child_id) if c is not None})   # Switch-Zeit zieht um
    return _back()


@router.post("/settings/nintendo/control", dependencies=[Depends(_enabled)])
def nintendo_control(request: Request, console_id: int = Form(...), on: str = Form(""),
                     sess: ParentSession = Depends(csrf_protect), db: Session = Depends(get_db)):
    try:
        if on == "1":
            nintendo.enable_control(db, console_id)
        else:
            nintendo.disable_control(db, console_id)
    except LookupError:
        raise HTTPException(404)
    except ValueError:
        db.rollback()
        return _error(request, db, sess, "not_controllable")
    _poll_soon(db)
    db.commit()
    return _back()


@router.post("/settings/nintendo/unlink", dependencies=[Depends(_enabled)])
async def nintendo_unlink(request: Request, sess: ParentSession = Depends(csrf_protect),
                          db: Session = Depends(get_db)):
    row = nintendo.link(db)
    if row is not None and row.session_token and row.status != nintendo.REAUTH \
            and any(c.control or c.backup for c in nintendo.consoles(db)):
        # Erst die gesicherten Einstellungen der Switch zurückschreiben (gleicher Weg wie der Hintergrund-Abruf)
        for con in nintendo.consoles(db):
            con.control = False
        db.commit()
        status = await nintendo.poll_now(nintendo._family(db))
        db.expire_all()
        if status != nintendo.REAUTH and nintendo.pending_restore(db):
            return _error(request, db, sess, "restore_failed")
    nintendo.unlink(db)
    db.commit()
    return _back()
