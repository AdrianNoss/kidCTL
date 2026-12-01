"""Einstellungen → Datenträger: gesehene USB-Datenträger der Familie erlauben, entziehen, entfernen (alle Eltern)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MediaDevice, ParentSession
from ..security import csrf_protect

router = APIRouter()

ACTIONS = {"allow", "revoke", "delete"}


@router.post("/settings/usb/{dev_id}/{action}")
async def usb_device(dev_id: int, action: str, sess: ParentSession = Depends(csrf_protect),
                     db: Session = Depends(get_db)):
    row = db.get(MediaDevice, dev_id)
    if row is None or action not in ACTIONS:
        raise HTTPException(404)
    if action == "delete":
        db.delete(row)
    else:
        row.allowed = action == "allow"
    db.commit()
    from .pwa import _push_family
    await _push_family(db)
    return RedirectResponse("/settings/familie?saved=usb#datentraeger", status_code=303)
