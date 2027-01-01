"""Newsletter: Neuigkeiten (neue Versionen, Funktionen) an alle Familien mit Zustimmung.

Opt-in je Familie (``Family.newsletter_at``), Standard aus. Jedes Elternteil mit bestätigter Adresse bekommt die Mail in
seiner Sprache (Englisch nur, wenn ein englischer Text da ist). Jede Mail hat einen Abmeldelink (HMAC-signiert,
ohne Anmeldung) und die Header ``List-Unsubscribe``/``List-Unsubscribe-Post`` (Abmelden mit einem Klick, RFC 8058).
"""

from __future__ import annotations

import hashlib
import hmac
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import accounts, i18n
from .config import settings
from .models import Family, Membership, Newsletter, Parent, utcnow
from .tenant import family_session, platform_session

log = logging.getLogger("kidctl.newsletter")


# ---------- Abmeldelink ----------

def _sig(family_id: int) -> str:
    return hmac.new(settings.secret_key.encode(), f"newsletter-unsubscribe:{family_id}".encode(),
                    hashlib.sha256).hexdigest()[:32]


def unsubscribe_url(family_id: int) -> str:
    return f"{settings.base_url}/newsletter/unsubscribe/{family_id}/{_sig(family_id)}"


def valid_signature(family_id: int, sig: str) -> bool:
    return hmac.compare_digest(_sig(family_id), sig)


def unsubscribe(family_id: int) -> bool:
    """Zustimmung der Familie entfernen; ``True``, wenn sie bestand."""
    with platform_session() as db:
        family = db.get(Family, family_id)
        if family is None or family.newsletter_at is None:
            return False
        family.newsletter_at = None
        db.commit()
        log.info("Familie %s hat den Newsletter abbestellt", family_id)
        return True


# ---------- Empfänger und Versand ----------

def subscribed_families(db: Session) -> list[int]:
    return list(db.scalars(select(Family.id).where(Family.newsletter_at.is_not(None), Family.wrapped_key.is_not(None))
                           .order_by(Family.id)))


def _recipients(family_id: int) -> list[tuple[str, str, str]]:
    """(E-Mail, Sprache, Anrede) aller Eltern der Familie mit nutzbarer Adresse."""
    with family_session(family_id) as db:
        parents = db.scalars(select(Parent).join(Membership, Membership.parent_id == Parent.id)).all()
        return [(p.email, i18n.parent_language(p), p.display_name or p.username)
                for p in parents if accounts.email_usable(p)]


def mail_ctx(nl: Newsletter, lang: str, name: str, family_id: int | None) -> tuple[str, dict]:
    """(Sprache, Variablen) der Newsletter-Mail: Englisch für alle außer Deutsch, wenn ein englischer Text da ist,
    sonst Deutsch."""
    english = lang != "de" and nl.subject_en.strip() and nl.body_en.strip()
    subject, body = (nl.subject_en, nl.body_en) if english else (nl.subject_de, nl.body_de)
    from . import mdmail
    return ("en" if english else "de"), dict(name=name, nl_subject=subject.strip(), body=body.strip(),
                                             body_html=mdmail.to_html(body), preheader_text=mdmail.preheader(body),
                                             unsubscribe_url=unsubscribe_url(family_id) if family_id is not None else "")


def compose(nl: Newsletter, lang: str, name: str, family_id: int | None) -> tuple[str, str]:
    """Betreff und Textfassung (für Tests und Vorschau)."""
    from . import mailer
    use, ctx = mail_ctx(nl, lang, name, family_id)
    r = mailer.render("newsletter", use, **ctx)
    return r.subject, r.text


def send_test(nl: Newsletter, to: str) -> int:
    """Testversand an den Betreiber: beide Sprachen (sofern vorhanden). Anzahl gesendeter Mails."""
    sent = 0
    from . import mailer
    for lang in ("de", "en") if nl.subject_en.strip() and nl.body_en.strip() else ("de",):
        use, ctx = mail_ctx(nl, lang, to, None)
        ctx["nl_subject"] = "[Test] " + ctx["nl_subject"]
        sent += bool(mailer.send(to, "newsletter", use, **ctx))
    return sent


def unfinished() -> list[int]:
    """Newsletter, deren Versand ein Neustart unterbrochen hat."""
    with platform_session() as db:
        return list(db.scalars(select(Newsletter.id).where(Newsletter.status == "sending").order_by(Newsletter.id)))


def resume(newsletter_ids: list[int]) -> None:
    for newsletter_id in newsletter_ids:
        log.warning("Newsletter %s: unterbrochener Versand wird fortgesetzt", newsletter_id)
        try:
            deliver(newsletter_id)
        except Exception:
            log.exception("Newsletter %s: Versand fehlgeschlagen", newsletter_id)


def deliver(newsletter_id: int) -> None:
    """Versand im Hintergrund: an jedes Elternteil der Familien mit Zustimmung, danach Status „sent“. Der Fortschritt
    wird je Familie gespeichert; nach einem Neustart geht es dahinter weiter (höchstens eine Familie bekommt doppelt)."""
    with platform_session() as db:
        nl = db.get(Newsletter, newsletter_id)
        if nl is None or nl.status != "sending":
            return
        families = [f for f in subscribed_families(db) if f > nl.last_family_id]
        db.expunge(nl)
    for family_id in families:
        sent = 0
        try:
            sent = _deliver_family(nl, family_id)
        except Exception:   # eine kaputte Familie hält den Versand nicht auf
            log.exception("Newsletter %s: Versand an Familie %s fehlgeschlagen", newsletter_id, family_id)
        with platform_session() as db:
            row = db.get(Newsletter, newsletter_id)
            row.last_family_id = family_id
            row.families += 1
            row.recipients += sent
            db.commit()
    with platform_session() as db:
        row = db.get(Newsletter, newsletter_id)
        row.status, row.sent_at = "sent", utcnow()
        db.commit()
        log.info("Newsletter %s an %d Familien versendet (%d Mails)", newsletter_id, row.families, row.recipients)


def _deliver_family(nl: Newsletter, family_id: int) -> int:
    """An alle Eltern der Familie senden; Anzahl der zugestellten Mails."""
    from . import mailer
    url = unsubscribe_url(family_id)
    sent = 0
    for email, lang, name in _recipients(family_id):
        use, ctx = mail_ctx(nl, lang, name, family_id)
        sent += bool(mailer.send(email, "newsletter", use, headers={"List-Unsubscribe": f"<{url}>",
                                                                    "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
                                 **ctx))
    return sent
