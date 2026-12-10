"""Fest hinterlegter Repo-Schlüssel: packaging/repo/kidctl-repo.fpr passt zu kidctl-repo.asc.

Der Image-Workflow prüft die Signaturen des Repo-Archivs gegen diese beiden Dateien. Der Test überspringt sich,
solange sie fehlen.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2] / "packaging" / "repo"
ASC, FPR = REPO / "kidctl-repo.asc", REPO / "kidctl-repo.fpr"


def primary_fingerprints(asc: Path, home: Path) -> list[str]:
    """Fingerabdrücke der Hauptschlüssel in asc (ohne Import, eigener leerer GNUPGHOME)."""
    out = subprocess.run(["gpg", "--homedir", str(home), "--batch", "--with-colons", "--show-keys", str(asc)],
                         check=True, capture_output=True, text=True).stdout
    fprs, after_pub = [], False
    for line in out.splitlines():
        f = line.split(":")
        if f[0] == "fpr" and after_pub:
            fprs.append(f[9])   # erste fpr-Zeile nach „pub“ gehört zum Hauptschlüssel, spätere zu Unterschlüsseln
        after_pub = f[0] == "pub"
    return fprs


@pytest.mark.skipif(not (ASC.exists() and FPR.exists()), reason="kidctl-repo.asc/.fpr noch nicht im Repo")
@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg fehlt")
def test_fpr_passt_zu_asc(tmp_path):
    lines = FPR.read_text().splitlines()
    assert len(lines) == 1, "kidctl-repo.fpr: genau eine Zeile"
    fpr = lines[0].strip()
    assert re.fullmatch(r"[0-9A-F]{40}", fpr), "kidctl-repo.fpr: 40 Hex-Zeichen, Großbuchstaben"
    home = tmp_path / "gnupg"
    home.mkdir(mode=0o700)
    assert primary_fingerprints(ASC, home) == [fpr], "kidctl-repo.asc enthält genau den Schlüssel aus .fpr"
