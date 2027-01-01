"""Altersvorlagen: Startwerte beim Anlegen eines Kindes (spec.md, „Altersvorlagen“). Danach sind alle Werte normale
Einstellungen des Kindes; die gewählte Altersstufe wird nicht gespeichert."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from sqlalchemy.orm import Session

from . import webfilter
from .i18n import N_
from .models import Child, ChildAppRule, WeekdayRule

START = time(8, 0)
AI_CATEGORY = "cat:ai"
BUNDLES = ("wikipedia", "anton", "scratch")   # Freigaben im Modus „Nur freigegebene Websites“
LISTS = (*webfilter.DEFAULT_LISTS, "hagezi-gambling")


@dataclass(frozen=True)
class Day:
    quota: int
    games: int | None   # None = kein eigenes Spiele-Limit
    end: time


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    week: Day
    weekend: Day
    web_mode: str
    ai_sites_blocked: bool
    ai_minutes: int | None   # Limit für KI-Programme; 0 = gesperrt, None = keins


PRESETS = {x.id: x for x in [
    Preset("6-9", N_("6–9 Jahre"), Day(30, 20, time(19)), Day(60, 40, time(19)), "whitelist", True, 0),
    Preset("10-12", N_("10–12 Jahre"), Day(60, 30, time(20)), Day(90, 60, time(20)), "blacklist", True, 0),
    Preset("13-15", N_("13–15 Jahre"), Day(90, 60, time(21)), Day(150, 90, time(22)), "blacklist", False, 30),
    Preset("16", N_("Ab 16 Jahren"), Day(150, None, time(22)), Day(240, None, time(23)), "blacklist", False, None),
]}


def new_child(db: Session, name: str, preset: Preset | None) -> Child:
    """Legt ein Kind an (ohne Commit); ohne Vorlage mit den allgemeinen Standardwerten."""
    days = [Day(60, None, time(20))] * 7 if preset is None else [preset.week] * 5 + [preset.weekend] * 2
    child = Child(name=name, rules=[
        WeekdayRule(weekday=i, quota_minutes=d.quota, game_minutes=d.games, window_start=START, window_end=d.end)
        for i, d in enumerate(days)
    ])
    db.add(child)
    db.flush()
    if preset is not None:
        # Freigaben, Sperrlisten und KI-Sperre unabhängig vom Modus hinterlegen: Nach einem Moduswechsel gelten sie sofort
        webfilter.save_child_settings(db, child, preset.web_mode, True, set(BUNDLES), [], [], set(LISTS),
                                      {"ai"} if preset.ai_sites_blocked else set())
        if preset.ai_minutes is not None:
            db.add(ChildAppRule(child_id=child.id, key=AI_CATEGORY, free=False, limit_minutes=preset.ai_minutes))
    return child
