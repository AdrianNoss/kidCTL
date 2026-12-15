"""Vertrauensmodus (K13): Hinweise an das Kind bei weichen Grenzen (Bildschirmzeit, Spielzeit, Limits je Programm).

Statt abzumelden bzw. zu schließen: Vorwarnungen vor dem Ende, einmal „aufgebraucht – deine Eltern werden
informiert“, danach alle 15 min eine Erinnerung. Spiele/Programme nur, solange sie laufen. Das harte Ende (Zeitfenster,
Sperrzeit, Notbremse) regeln weiter Enforcer, Spiele- und Programm-Limit. Die Eltern informiert der Server.
"""

from __future__ import annotations

from datetime import date

from kidctl_common import i18n
from kidctl_common.i18n import _, ngettext

REMIND_EVERY = 15 * 60   # Sekunden Überziehung zwischen zwei Erinnerungen
SCREEN, GAMES = "screen", "games"


def _fmt(seconds: int) -> str:
    minutes = max(1, round(seconds / 60))
    return ngettext("{n} Minute", "{n} Minuten", minutes).format(n=minutes)


class ScreenTexts:
    warn_minutes = (15, 5, 1)
    @property
    def action(self) -> str:
        return _("Verlängerung anfordern")

    def warn(self, seconds: int) -> tuple[str, str]:
        return _("Bildschirmzeit"), _("Noch {time} – danach bist du über deiner Zeit und deine Eltern werden "
                                      "informiert.").format(time=_fmt(seconds))

    def done(self) -> tuple[str, str]:
        return _("Bildschirmzeit aufgebraucht"), _("Deine Eltern werden informiert. Du kannst weitermachen – teil dir "
                                                   "die Zeit gut ein.")

    def over(self, seconds: int) -> tuple[str, str]:
        return _("Über der Zeit"), _("Du bist seit {time} über deiner Bildschirmzeit.").format(time=_fmt(seconds))


class GameTexts(ScreenTexts):
    warn_minutes = (5, 1)

    @property
    def action(self) -> str:
        return _("Mehr Spielzeit anfragen")

    def warn(self, seconds: int) -> tuple[str, str]:
        return _("Spielzeit"), _("Noch {time} Spielzeit – danach bist du über deiner Zeit und deine Eltern werden "
                                 "informiert.").format(time=_fmt(seconds))

    def done(self) -> tuple[str, str]:
        return _("Spielzeit aufgebraucht"), _("Deine Eltern werden informiert. Spiele bleiben offen.")

    def over(self, seconds: int) -> tuple[str, str]:
        return _("Über der Spielzeit"), _("Du bist seit {time} über deiner Spielzeit.").format(time=_fmt(seconds))


class AppTexts(ScreenTexts):
    """``label()`` = Name des Programms bzw. der Kategorie in der aktuellen Sprache."""
    warn_minutes = (5, 1)

    def __init__(self, label) -> None:
        self.label = label

    def warn(self, seconds: int) -> tuple[str, str]:
        name = self.label()
        return name, _("Noch {time} für {name} – danach bist du über deiner Zeit und deine Eltern werden "
                       "informiert.").format(time=_fmt(seconds), name=name)

    def done(self) -> tuple[str, str]:
        name = self.label()
        return (_("Zeit für {name} aufgebraucht").format(name=name),
                _("Deine Eltern werden informiert. {name} bleibt offen.").format(name=name))

    def over(self, seconds: int) -> tuple[str, str]:
        name = self.label()
        return name, _("Du bist seit {time} über deiner Zeit für {name}.").format(time=_fmt(seconds), name=name)


class TrustNotifier:
    def __init__(self, desktop, lang_of=lambda user: "de") -> None:
        self.desktop, self.lang_of = desktop, lang_of
        self.day: date | None = None
        # (User, Grenze) -> (gesendete Vorwarnstufen, Anzahl Erinnerungen; -1 = noch nicht über der Grenze)
        self.warned: dict[tuple[str, str], set[int]] = {}
        self.over: dict[tuple[str, str], int] = {}

    async def step(self, user: str, uid: int, day: date, key: str, soft: int, active: bool, texts,
                   on_action=None) -> None:
        """``soft`` = Rest bis zur weichen Grenze in Sekunden (negativ = Überziehung); ``active`` = Hinweise jetzt
        zeigen (Bildschirmzeit immer, Spiele/Programme nur, wenn sie laufen)."""
        if day != self.day:
            self.day, self.warned, self.over = day, {}, {}
        ident = (user, key)
        if soft > 0:
            self.over.pop(ident, None)   # mehr Zeit bekommen -> wieder scharf
            warned = self.warned.setdefault(ident, set())
            warned.intersection_update({m for m in texts.warn_minutes if soft <= m * 60})
            due = [m for m in texts.warn_minutes if soft <= m * 60 and m not in warned]
            if due and active:
                warned.update(due)
                with i18n.use(self.lang_of(user)):
                    title, body = texts.warn(soft)
                    action = texts.action
                await self._notify(user, uid, title, body, min(due) == 1, on_action, action)
            return
        level = -soft // REMIND_EVERY
        done = self.over.get(ident, -1)
        if level <= done or not active:
            return
        self.over[ident] = level
        with i18n.use(self.lang_of(user)):
            title, body = texts.done() if done < 0 else texts.over(-soft)
            action = texts.action
        await self._notify(user, uid, title, body, done < 0, on_action, action)

    async def _notify(self, user, uid, title, body, critical, on_action, action) -> None:
        kw = {"action": action} if action and on_action is not None else {}
        await self.desktop.notify(user, uid, title, body, critical=critical, on_action=on_action, **kw)
