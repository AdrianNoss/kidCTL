"""USB-Datenträger: gesehene und erlaubte Datenträger je Familie, Sperre je Kind (``Child.usb_block``).

Der Agent meldet angeschlossene Datenträger (``media_report``); Eltern erlauben sie unter *Einstellungen →
Datenträger* oder im Chat (Freigabe-Anfrage ``usb:<Seriennummer>``). Die Policy enthält die erlaubten
Seriennummern (``Policy.usb_allowed``) und je Kind ``usb_block``.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from kidctl_common import protocol as p

from .i18n import N_, _
from .models import MediaDevice, utcnow

KINDS = {"disk": N_("USB-Datenträger"), "card": N_("Speicherkarte"), "optical": N_("CD/DVD"),
         "phone": N_("Handy/Kamera")}
_KEY = re.compile(r"^usb:" + p.USB_SERIAL_PATTERN[1:])
MAX_DEVICES = 200   # je Familie; älteste nicht erlaubte fallen heraus


def valid_key(key: str) -> str | None:
    return key if _KEY.match(key) else None


def serial_of(key: str) -> str:
    return key.removeprefix("usb:")


def label(dev: MediaDevice) -> str:
    name = " ".join(x for x in (dev.vendor, dev.model) if x).strip()
    return name or _(KINDS.get(dev.kind, KINDS["disk"]))


def fmt_size(size: int) -> str:
    if size <= 0:
        return ""
    gb = size / 1e9
    return f"{gb:.0f} GB" if gb >= 10 else f"{gb:.1f} GB" if gb >= 1 else f"{size / 1e6:.0f} MB"


def devices(db: Session) -> list[MediaDevice]:
    """Erlaubte zuerst, dann nach zuletzt gesehen."""
    return list(db.scalars(select(MediaDevice).order_by(MediaDevice.allowed.desc(), MediaDevice.last_seen.desc())))


def allowed_serials(db: Session) -> list[str]:
    return sorted(db.scalars(select(MediaDevice.serial).where(MediaDevice.allowed.is_(True))))


def record(db: Session, device_id: int, report: p.MediaReport) -> bool:
    """Gemeldete Datenträger übernehmen. True, wenn ein neues Gerät dazukam."""
    now, new = utcnow(), False
    for d in report.devices:
        if d.serial is None:
            continue
        row = db.scalar(select(MediaDevice).where(MediaDevice.serial == d.serial))
        if row is None:
            row = MediaDevice(serial=d.serial, first_seen=now)
            db.add(row)
            new = True
        row.kind, row.vendor, row.model = d.kind, d.vendor.strip()[:64], d.model.strip()[:128]
        row.size_bytes = d.size_bytes or row.size_bytes or 0
        row.last_seen, row.last_device_id = now, device_id
    if new:
        db.flush()
        rest = db.scalars(select(MediaDevice).where(MediaDevice.allowed.is_(False))
                          .order_by(MediaDevice.last_seen.desc()).offset(MAX_DEVICES)).all()
        for row in rest:
            db.delete(row)
    db.commit()
    return new


def allow(db: Session, serial: str, name: str = "", kind: str = "disk") -> MediaDevice:
    """Datenträger erlauben (legt ihn an, falls der Server ihn noch nicht kennt, z. B. Anfrage aus der Warteschlange)."""
    row = db.scalar(select(MediaDevice).where(MediaDevice.serial == serial))
    if row is None:
        row = MediaDevice(serial=serial, kind=kind if kind in KINDS else "disk", model=name.strip()[:128])
        db.add(row)
    row.allowed = True
    return row


def old_devices(devices) -> list[str]:
    """Geräte, deren Agent USB-Datenträger noch nicht sperren kann."""
    return sorted(d.name for d in devices if (d.protocol_version or 0) > 0
                  and p.FEATURE_USB not in (d.features or "").split(","))
