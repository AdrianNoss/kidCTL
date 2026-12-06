#!/usr/bin/env python3
"""RPM-Pakete für Fedora und openSUSE bauen (``noarch``): kidctl, kidctl-selinux, kidctl-plasma, kidctl-gnome.

    packaging/rpm/build-rpm.py <ausgabe-ordner>               braucht rpmbuild und selinux-policy-devel
    packaging/rpm/build-rpm.py <ausgabe-ordner> --container   dasselbe in einem Fedora-Container (podman)

Version aus ``packaging/arch/PKGBUILD`` (pkgver/pkgrel); Vorab-Version der Testinstanz ``0.52.0dev3`` wird
``0.52.0~dev3`` (rpm sortiert „~“ vor das Release, wie dpkg). Quelle ist ein Auszug des Repos als Tarball
(Zeitstempel = letzter Commit). Signiert wird nicht hier, sondern im Release-Skript (``kidctl-repo-build.sh``).
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "packaging" / "rpm"
sys.path.insert(0, str(ROOT / "common"))
from kidctl_common.version import deb_version  # noqa: E402

CONTAINER = "registry.fedoraproject.org/fedora:45"
# Bestandteile der Quelle (Rest des Repos gehört nicht ins Paket)
SOURCES = ("agent/kidctl_agent", "common/kidctl_common", "tray/kidctl_tray", "packaging/arch", "packaging/rpm",
           "packaging/mounts", "packaging/dns", "packaging/usb", "packaging/sddm", "packaging/gnome", "LICENSE")
EXCLUDE = re.compile(r"(__pycache__|\.pyc$|/tests?/|/selinux/(tmp/|kidctl\.pp$))")


def version() -> tuple[str, str]:
    text = (ROOT / "packaging" / "arch" / "PKGBUILD").read_text()
    ver = re.search(r"^pkgver=(\S+)", text, re.M).group(1)
    rel = re.search(r"^pkgrel=(\S+)", text, re.M).group(1)
    return deb_version(ver), rel


def mtime() -> int:
    try:
        return int(subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%ct"], capture_output=True,
                                  text=True, check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return int(time.time())


def source_tarball(dest: Path, ver: str) -> Path:
    """``kidctl-<ver>.tar.gz`` mit Ordner ``kidctl-<ver>/`` (Besitzer root, feste Zeitstempel)."""
    ts, top = mtime(), f"kidctl-{ver}"
    out = dest / f"{top}.tar.gz"
    with tarfile.open(out, "w:gz", format=tarfile.GNU_FORMAT) as tar:
        for src in SOURCES:
            path = ROOT / src
            files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
            for f in files:
                rel = f.relative_to(ROOT).as_posix()
                if EXCLUDE.search("/" + rel):
                    continue
                data = f.read_bytes()
                ti = tarfile.TarInfo(f"{top}/{rel}")
                ti.size, ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = len(data), ts, 0, 0, "root", "root"
                ti.mode = 0o755 if os.access(f, os.X_OK) else 0o644
                tar.addfile(ti, io.BytesIO(data))
    return out


def build(out_dir: Path) -> list[Path]:
    if not shutil.which("rpmbuild"):
        sys.exit("rpmbuild fehlt – mit --container im Fedora-Container bauen")
    ver, rel = version()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kidctl-rpm-") as tmp:
        top = Path(tmp)
        for d in ("SOURCES", "BUILD", "RPMS", "SRPMS", "SPECS"):
            (top / d).mkdir()
        source_tarball(top / "SOURCES", ver)
        subprocess.run(["rpmbuild", "-bb", "--define", f"_topdir {top}", "--define", f"kidctl_version {ver}",
                        "--define", f"kidctl_release {rel}", "--define", "_buildhost kidctl",
                        "--define", "source_date_epoch_from_changelog 0",
                        "--define", "use_source_date_epoch_as_buildtime 1",
                        "--define", "clamp_mtime_to_source_date_epoch 1",
                        str(HERE / "kidctl.spec")], check=True, env={**os.environ, "SOURCE_DATE_EPOCH": str(mtime())})
        rpms = []
        for f in sorted((top / "RPMS").rglob("*.rpm")):
            rpms.append(Path(shutil.copy2(f, out_dir / f.name)))
    return rpms


def build_in_container(out_dir: Path) -> None:
    """Fedora-Container (podman, nur lesend eingebundenes Repo) mit rpm-build und selinux-policy-devel."""
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    script = ("dnf -y -q install rpm-build selinux-policy-devel python3 git-core >/dev/null && "
              "git config --global --add safe.directory /src && "
              "python3 /src/packaging/rpm/build-rpm.py /out")
    subprocess.run(["podman", "run", "--rm", "-v", f"{ROOT}:/src:ro,z", "-v", f"{out_dir}:/out:z",
                    CONTAINER, "bash", "-c", script], check=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    if "--container" in sys.argv:
        build_in_container(Path(args[0]))
    else:
        for rpm in build(Path(args[0])):
            print(rpm)
