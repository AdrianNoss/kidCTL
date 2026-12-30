"""Familienpause mit erlaubten Programmen: Vorwarnung, danach laufen nur noch „Zählt nicht“-Programme.

Hier nur Zustand und Hinweise je User; das Schließen übernimmt die Programmkontrolle (``watcher``, Menge
``pause_users``). Ohne erlaubte Programme ist die Pause eine normale Sperre (``rules.LOCKED``, Enforcer).
"""

from __future__ import annotations

import logging

from kidctl_common import i18n
from kidctl_common.i18n import _

from .accounting import boottime
from .rules import Decision
from .sessions import SessionInfo

log = logging.getLogger("kidctl.pause")


class FamilyPause:
    def __init__(self, desktop, clock=boottime, lang_of=lambda user: "de") -> None:
        self.desktop, self.clock, self.lang_of = desktop, clock, lang_of
        self.deadline: dict[str, float] = {}   # User -> Ende der Vorwarnung (BOOTTIME)
        self.active: set[str] = set()          # hier laufen nur noch erlaubte Programme
        self._reminded: set[str] = set()
        self._present: set[str] = set()        # User mit Sitzung im letzten Schritt

    async def step(self, sessions: list[SessionInfo], decisions: dict[str, Decision], grace: dict[str, int]) -> bool:
        """Zustand fortschreiben; ``grace`` = Vorwarnzeit (Sekunden) je pausiertem User. True = ``active`` geändert."""
        before = set(self.active)
        uids = {s.user: s.uid for s in sessions if s.is_user_session and s.user in decisions}
        now = self.clock()
        for user in (self.active | set(self.deadline)) - {u for u, d in decisions.items() if d.pause}:
            self.active.discard(user)
            self.deadline.pop(user, None)
            if user in uids and decisions.get(user) is not None and decisions[user].allowed:
                await self._notify(user, uids[user], lambda: (_("Familienpause beendet"),
                                                              _("Du kannst wieder alle freigegebenen Programme nutzen.")))
        for user, d in decisions.items():
            if not d.pause:
                continue
            if user in self.active:
                if user in uids and user not in self._present and d.allowed:   # in der Pause angemeldet
                    await self._notify(user, uids[user], lambda: (_("Familienpause"), _("Nur erlaubte Programme laufen.")))
            elif user not in uids:   # nicht angemeldet: gilt ab der nächsten Anmeldung sofort
                self._activate(user)
            elif user not in self.deadline:
                if not d.allowed:    # Zeitende: der Enforcer meldet ohnehin ab
                    continue
                seconds = grace.get(user, 60)
                if seconds <= 0:
                    self._activate(user)
                    await self._notify(user, uids[user], lambda: (
                        _("Familienpause"), _("Alle anderen Programme werden jetzt geschlossen. Nur erlaubte laufen weiter.")))
                    continue
                self.deadline[user] = now + seconds
                await self._warn(user, uids[user], seconds)
            elif now >= self.deadline[user]:
                self._activate(user)
            elif grace.get(user, 60) > 60 and self.deadline[user] - now <= 60 and user not in self._reminded:
                self._reminded.add(user)
                await self._warn(user, uids[user], 60)
        self._reminded &= set(self.deadline)
        self._present = set(uids)
        return self.active != before

    def _activate(self, user: str) -> None:
        self.deadline.pop(user, None)
        self.active.add(user)
        log.info("Familienpause für %s: nur noch erlaubte Programme", user)

    async def _warn(self, user: str, uid: int, seconds: int) -> None:
        await self._notify(user, uid, lambda: (
            _("Familienpause"), _("In {n} min werden alle Programme außer den erlaubten geschlossen – bitte speichern.")
            .format(n=max(1, round(seconds / 60)))))

    async def _notify(self, user: str, uid: int, texts) -> None:
        with i18n.use(self.lang_of(user)):
            title, body = texts()
        await self.desktop.notify(user, uid, title, body, critical=True)
