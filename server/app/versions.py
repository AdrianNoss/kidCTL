"""Neueste Agent-Version im Pacman-Repository (``<data>/repo/kidctl-<ver>-<rel>-any.pkg.tar.zst``), im
APT-Repository (``<data>/repo/deb/pool/main/kidctl_<ver>-<rel>_amd64.deb``) bzw. im RPM-Repository
(``<data>/repo/rpm/kidctl-<ver>-<rel>.noarch.rpm``) und Vergleich mit der Version, die ein Gerät beim Verbinden
meldet. Alle werden aus demselben Stand gebaut (gleiche Versionsnummer).

Windows getrennt (eigener Bau, eigene Veröffentlichung): Installer ``<data>/repo/windows/KidCTL-Setup-<ver>.exe``;
die Agenten aktualisieren sich selbst (``latest.json``).

Testinstanz: Vorab-Versionen aus dem Branch ``dev`` (``0.48.0dev312``, im APT- und RPM-Repo ``0.48.0~dev312``) sind kleiner als
das Release derselben Nummer (``kidctl_common.version``)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from kidctl_common.version import PATTERN, normalize, version_key

from .config import settings

PKG = re.compile(rf"^kidctl-({PATTERN})-(\d+)-any\.pkg\.tar\.(?:zst|xz)$")
DEB = re.compile(r"^kidctl_(\d+(?:\.\d+)*(?:~dev\d+)?)-(\d+)_(?:amd64|all)\.deb$")
DEB_POOL = Path("deb") / "pool" / "main"
RPM = re.compile(r"^kidctl-(\d+(?:\.\d+)*(?:~dev\d+)?)-(\d+)\.noarch\.rpm$")
RPM_DIR = Path("rpm")
WIN = re.compile(rf"^KidCTL-Setup-({PATTERN})\.exe$")
WIN_DIR = Path("windows")
_cache: tuple[tuple[float, ...], "Release | None"] | None = None
_win_cache: tuple[float, "Release | None"] | None = None


@dataclass(frozen=True)
class Release:
    version: str
    published: datetime   # UTC ohne Zeitzone (wie die DB)


_key = version_key


def latest(repo: Path | None = None) -> Release | None:
    """Neueste Version im Repository (zwischengespeichert, bis sich das Verzeichnis ändert)."""
    global _cache
    repo = repo or Path(settings.data_dir) / "repo"
    try:
        mtime = (repo.stat().st_mtime, *((repo / d).stat().st_mtime if (repo / d).is_dir() else 0
                                         for d in (DEB_POOL, RPM_DIR)))
    except OSError:
        return None
    if _cache is not None and _cache[0] == mtime:
        return _cache[1]
    best = None
    candidates = [(f, PKG) for f in repo.iterdir()]
    if (repo / DEB_POOL).is_dir():
        candidates += [(f, DEB) for f in (repo / DEB_POOL).iterdir()]
    if (repo / RPM_DIR).is_dir():
        candidates += [(f, RPM) for f in (repo / RPM_DIR).iterdir()]
    for f, pattern in candidates:
        m = pattern.match(f.name)
        if m and (best is None or _key(m.group(1)) > _key(best[0])):
            best = (normalize(m.group(1)), f.stat().st_mtime)
    release = Release(best[0], datetime.fromtimestamp(best[1], timezone.utc).replace(tzinfo=None)) if best else None
    _cache = (mtime, release)
    return release


def latest_windows(repo: Path | None = None) -> Release | None:
    """Neuester Windows-Installer (zwischengespeichert, bis sich das Verzeichnis ändert)."""
    global _win_cache
    folder = (repo or Path(settings.data_dir) / "repo") / WIN_DIR
    try:
        mtime = folder.stat().st_mtime
    except OSError:
        return None
    if _win_cache is not None and _win_cache[0] == mtime:
        return _win_cache[1]
    best = None
    for f in folder.iterdir():
        m = WIN.match(f.name)
        if m and (best is None or _key(m.group(1)) > _key(best[0])):
            best = (m.group(1), f.stat().st_mtime)
    release = Release(best[0], datetime.fromtimestamp(best[1], timezone.utc).replace(tzinfo=None)) if best else None
    _win_cache = (mtime, release)
    return release


@dataclass(frozen=True)
class Installer:
    name: str
    version: str
    size: int
    published: datetime   # UTC ohne Zeitzone (wie die DB)


def windows_installers(repo: Path | None = None) -> list[Installer]:
    """Windows-Installer für die Download-Seite, neuester zuerst (nur Dateien nach dem Namensmuster)."""
    folder = (repo or Path(settings.data_dir) / "repo") / WIN_DIR
    found = []
    try:
        for f in folder.iterdir():
            m = WIN.match(f.name)
            if m and f.is_file():
                st = f.stat()
                found.append(Installer(f.name, m.group(1), st.st_size,
                                       datetime.fromtimestamp(st.st_mtime, timezone.utc).replace(tzinfo=None)))
    except OSError:
        return []
    return sorted(found, key=lambda i: _key(i.version), reverse=True)


def update_for(agent_version: str, release: Release | None = None, platform: str = "linux") -> str | None:
    """Neuere Version, falls der Agent veraltet ist (sonst/unbekannt: ``None``)."""
    if release is None:
        release = latest_windows() if platform == "windows" else latest()
    if release is None or not agent_version or not re.match(r"^\d", agent_version):
        return None
    return release.version if _key(agent_version) < _key(release.version) else None
