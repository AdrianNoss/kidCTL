#!/usr/bin/env python3
"""Signiertes RPM-Repository (dnf/zypper) aus .rpm-Dateien erzeugen.

    packaging/rpm/rpm-repo.py <rpms-ordner> <repo-ordner> --key <fingerabdruck>

Ablauf: alte kidctl-Pakete im Repo entfernen, neue kopieren, jedes Paket mit ``rpmsign --addsign`` signieren
(OpenPGP-Schlüssel aus ``$GNUPGHOME``, wie Pacman- und APT-Repo, siehe packaging/repo/common.sh), Metadaten mit
``createrepo_c`` erzeugen und ``repodata/repomd.xml`` abgetrennt signieren (``repomd.xml.asc``, für
``repo_gpgcheck=1``). Braucht ``rpmsign`` und ``createrepo_c`` (Arch: ``sudo pacman -S rpm-tools createrepo_c``).
Einbinden auf dem Kinderrechner: packaging/repo/kidctl-repo-client.sh.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

OWN = re.compile(r"^kidctl(-selinux|-plasma|-gnome)?-\d.*\.noarch\.rpm$")


def main() -> None:
    args = sys.argv[1:]
    if len(args) != 4 or args[2] != "--key":
        sys.exit(__doc__)
    src, repo, key = Path(args[0]), Path(args[1]), args[3]
    missing = [t for t in ("rpmsign", "createrepo_c", "gpg") if not shutil.which(t)]
    if missing:
        sys.exit(f"Fehlt: {', '.join(missing)} (Arch: sudo pacman -S rpm-tools createrepo_c)")
    rpms = sorted(p for p in src.glob("*.rpm") if OWN.match(p.name))
    if not any(p.name.startswith("kidctl-") and p.name[7].isdigit() for p in rpms):
        sys.exit(f"keine kidctl-Pakete in {src}")
    repo.mkdir(parents=True, exist_ok=True)
    for old in repo.glob("*.rpm"):
        if OWN.match(old.name):
            old.unlink()
    targets = [Path(shutil.copy2(p, repo / p.name)) for p in rpms]
    gnupg = os.environ.get("GNUPGHOME", str(Path.home() / ".gnupg"))
    subprocess.run(["rpmsign", "--addsign", "--define", f"_gpg_name {key}", "--define", f"_gpg_path {gnupg}",
                    *map(str, targets)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["createrepo_c", "--quiet", "--update", "--no-database", str(repo)], check=True)
    repomd = repo / "repodata" / "repomd.xml"
    subprocess.run(["gpg", "--batch", "--yes", "--armor", "--detach-sign", "--local-user", key,
                    "-o", f"{repomd}.asc", str(repomd)], check=True)
    for t in targets:
        print(t)


if __name__ == "__main__":
    main()
