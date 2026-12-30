"""Anzeigetexte und Formatierung (ohne Qt, testbar). Sprache: Sitzung des Kindes (Umgebung der Tray-App),
sonst ``/etc/locale.conf``; ``de*`` -> Deutsch, ``es*`` -> Spanisch, sonst Englisch."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from kidctl_common import i18n
from kidctl_common import tray as t
from kidctl_common.i18n import N_, _, ngettext
from kidctl_common.protocol import ChatMessage

i18n.install(Path(__file__).parent / "locale")

REASON = {
    "quota": N_("Bildschirmzeit für heute aufgebraucht"),
    "window_not_open": N_("Die erlaubte Zeit hat noch nicht begonnen"),
    "window_closed": N_("Die erlaubte Zeit ist für heute vorbei"),
    "locked": N_("Von deinen Eltern gesperrt"),
    "blocked": N_("Jetzt ist Sperrzeit"),
}


def setup_language(environ=os.environ) -> str:
    """Sprache der Tray-App festlegen (einmal beim Start)."""
    if sys.platform == "win32":
        from .winplatform import user_language
        lang = user_language()
    else:
        lang = i18n.from_environ(dict(environ)) or i18n.system_language()
    i18n.set_current(lang)
    return lang


def fmt_duration(seconds: int) -> str:
    minutes = max(0, seconds) // 60
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60}:{minutes % 60:02d} h" if i18n.current() == "de" else i18n.fmt_minutes(minutes)


def level(state: t.TrayState) -> str:
    if state.allowed and state.trust and state.over_seconds:   # Vertrauensmodus: über der Zeit, aber erlaubt
        return "warning"
    if not state.allowed or state.remaining_seconds <= 5 * 60:
        return "critical"
    if state.remaining_seconds <= 15 * 60:
        return "warning"
    return "ok"


def status_line(state: t.TrayState) -> str:
    if not state.allowed and state.reason == "blocked" and state.block:
        if state.block.name:
            return _("Sperrzeit „{name}“ bis {end} Uhr").format(name=state.block.name, end=f"{state.block.end:%H:%M}")
        return _("Sperrzeit bis {end} Uhr").format(end=f"{state.block.end:%H:%M}")
    if not state.allowed:
        reason = REASON.get(state.reason or "")
        return _(reason) if reason else _("Keine Bildschirmzeit")
    if state.trust and state.over_seconds:
        return _("+{time} über der Zeit").format(time=fmt_duration(state.over_seconds))
    if state.until:
        return _("Noch {time} (bis {end} Uhr)").format(time=fmt_duration(state.remaining_seconds),
                                                      end=f"{state.until:%H:%M}")
    if state.window_end:
        return _("Noch {time} (heute bis {end} Uhr)").format(time=fmt_duration(state.remaining_seconds),
                                                            end=f"{state.window_end:%H:%M}")
    return _("Noch {time}").format(time=fmt_duration(state.remaining_seconds))


def detail_lines(state: t.TrayState) -> list[str]:
    lines = [status_line(state),
             _("Heute genutzt: {used} von {allowed}").format(used=fmt_duration(state.used_seconds),
                                                             allowed=fmt_duration(state.allowed_minutes * 60))]
    if state.switch_seconds:   # Nintendo Switch zählt mit (ältere Agenten senden 0)
        lines.append(_("davon Nintendo Switch: {time}").format(time=fmt_duration(state.switch_seconds)))
    if state.allowed and state.family_pause:   # nur erlaubte Programme laufen (ältere Agenten senden False)
        lines.insert(1, _("Familienpause bis {end} Uhr – nur erlaubte Programme").format(
            end=f"{state.family_pause_until.astimezone():%H:%M}") if state.family_pause_until
            else _("Familienpause bis zur Freigabe – nur erlaubte Programme"))
    if state.allowed and state.free:   # nur Programme offen, die nicht zählen (ältere Agenten senden False)
        lines.insert(1, _("Die Zeit läuft gerade nicht"))
    if state.window_start and state.window_end:
        lines.append(_("Erlaubt: {start}–{end} Uhr").format(start=f"{state.window_start:%H:%M}",
                                                            end=f"{state.window_end:%H:%M}"))
    if state.blocks:
        lines.append(_("Sperrzeiten: {list} Uhr").format(list=", ".join(
            f"{b.name + ' ' if b.name else ''}{b.start:%H:%M}–{b.end:%H:%M}" for b in state.blocks)))
    if state.trust:
        lines.append(_("Vertrauensmodus: Bist du über der Zeit, werden deine Eltern informiert"))
    if state.game_limit_minutes is not None and state.trust and state.game_over_seconds:
        lines.append(_("Spielzeit: +{time} über der Zeit").format(time=fmt_duration(state.game_over_seconds)))
    elif state.game_limit_minutes is not None:
        left = max(0, state.game_limit_minutes * 60 - state.game_used_seconds)
        lines.append(_("Spielzeit: noch {left} von {total}").format(
            left=fmt_duration(left), total=fmt_duration(state.game_limit_minutes * 60))
            if left else _("Spielzeit für heute aufgebraucht"))
    for lim in state.limits:   # Limits je Programm/Kategorie (Name übersetzt der Agent)
        left = max(0, lim.minutes * 60 - lim.used_seconds)
        if state.trust and not left and lim.used_seconds > lim.minutes * 60:
            lines.append(_("{name}: +{time} über der Zeit").format(
                name=lim.name, time=fmt_duration(lim.used_seconds - lim.minutes * 60)))
            continue
        lines.append(_("{name}: noch {left} von {total}").format(
            name=lim.name, left=fmt_duration(left), total=fmt_duration(lim.minutes * 60))
            if left else _("{name}: für heute aufgebraucht").format(name=lim.name))
    if not state.online:
        lines.append(_("Offline – Nachrichten werden gesendet, sobald Verbindung besteht"))
    elif state.pending_outbox:
        lines.append(ngettext("{n} Nachricht wird gesendet …", "{n} Nachrichten werden gesendet …",
                                   state.pending_outbox).format(n=state.pending_outbox))
    return lines


def local_time(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return i18n.fmt_datetime(dt.astimezone(), year=False)


def _until(t_) -> str:
    return _("bis {time} Uhr").format(time=f"{t_:%H:%M}")


def request_summary(m: ChatMessage) -> str:
    if m.request_target == "games":
        return _("+{n} min Spielzeit").format(n=m.requested_minutes or 0)
    parts = []
    if m.requested_minutes:
        parts.append(f"+{m.requested_minutes} min")
    if m.requested_window_end:
        parts.append(_until(m.requested_window_end))
    return _(" und ").join(parts)


def request_status(m: ChatMessage) -> str:
    if m.status == "approved":
        parts = []
        if m.approved_minutes:
            parts.append(f"+{m.approved_minutes} min")
        if m.approved_window_end:
            parts.append(_until(m.approved_window_end))
        return "✔ " + _("Genehmigt") + (f": {_(' und ').join(parts)}" if parts else "")
    return {"pending": "⏳ " + _("Wartet auf Antwort"), "rejected": "✘ " + _("Abgelehnt"),
            "expired": _("Verfallen (Tag vorbei)")}.get(m.status or "", "")


def chore_label(c: t.TrayChore) -> str:
    """„Zimmer aufräumen (+15 min)“, nicht meldbar mit Grund."""
    text = f"{c.name} (+{c.minutes} min)"
    if not c.available:
        text += " – " + (_("schon gemeldet") if c.once else _("heute schon gemeldet"))
    return text


def chore_status(m: ChatMessage) -> str:
    if m.status == "approved":
        text = "✔ " + _("Bestätigt: +{n} min").format(n=m.approved_minutes or 0)
        if m.credit_day is not None and m.credit_day > m.created_at.date():
            text += " " + _("(für {day})").format(day=f"{m.credit_day:%d.%m.}")
        return text
    return {"pending": "⏳ " + _("Wartet auf Bestätigung"), "rejected": "✘ " + _("Nicht bestätigt"),
            "expired": _("Verfallen (nicht bestätigt)")}.get(m.status or "", "")


def kind_label(kind: str | None) -> str:
    return _("Website") if kind == "domain" else _("Datenträger") if kind == "usb" else _("Programm")


def access_status(m: ChatMessage) -> str:
    if m.status == "approved":
        return "✔ " + (_("Heute erlaubt") if m.access_scope == "today" else _("Dauerhaft erlaubt"))
    return {"pending": "⏳ " + _("Wartet auf Antwort"), "rejected": "✘ " + _("Abgelehnt")}.get(m.status or "", "")


def blocked_line(item: t.BlockedItem) -> str:
    """„Website · zuletzt 14:03 · 3×“"""
    parts = [kind_label(item.access_kind), _("zuletzt {time}").format(time=local_time(item.last_at))]
    if item.count > 1:
        parts.append(f"{item.count}×")
    return " · ".join(parts)


def paused_line() -> str:
    """Ruhemodus: Abo der Familie abgelaufen – nichts wird eingeschränkt."""
    return _("KidCTL ist pausiert – keine Einschränkungen")


def first_notice() -> str:
    """Einmaliger Hinweis beim ersten Anmelden nach der Zuordnung (offener Betrieb, kein verdeckter Modus)."""
    return "\n\n".join([
        _("Dieser Account wird von KidCTL verwaltet."),
        _("Deine Eltern legen fest, wann und wie lange du den Rechner nutzen kannst und welche Programme und Websites "
          "erlaubt sind."),
        _("Erfasst werden: Bildschirmzeit, genutzte Programme und Spiele mit ihrer Dauer, gesperrte Programme und "
          "Websites sowie die Nachrichten im Chat mit deinen Eltern."),
        _("Nicht erfasst werden: Inhalte von Websites, welche erlaubten Websites du besuchst, deine Eingaben, "
          "Bildschirminhalte und Dateien."),
        _("Das KidCTL-Symbol in der Taskleiste zeigt dir jederzeit deine Restzeit. Dort kannst du deinen Eltern auch "
          "schreiben und mehr Zeit anfragen."),
    ])


HOMEPAGE = "https://kidctl.de/"
SOURCE_URL = "https://github.com/AdrianNoss/kidCTL"
LICENSE_URL = "https://www.gnu.org/licenses/agpl-3.0.html"


def version() -> str:
    """Installierte KidCTL-Version: Agent und Tray kommen aus demselben Paket, maßgeblich ist der Agent."""
    try:
        from kidctl_agent import __version__
    except ImportError:   # nur Tray installiert (Entwicklung)
        from . import __version__
    return __version__


def about_html() -> str:
    """Inhalt des Info-Fensters (Linux und Windows gleich): Version und Links, kein Sicherheitskontakt für Kinder."""
    links = " · ".join(f'<a href="{url}">{label}</a>' for url, label in (
        (HOMEPAGE, _("Projektseite")), (SOURCE_URL, _("Quellcode")), (LICENSE_URL, _("Lizenz: AGPL-3.0"))))
    return (f"<p>{_('Version {version}').format(version=version())}</p>"
            f"<p>{_('KidCTL ist freie Software zur Begleitung der Bildschirmzeit.')}</p><p>{links}</p>")
