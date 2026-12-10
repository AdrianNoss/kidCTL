# Paket-Repository (Pacman und APT) – Interna

Bedienung (Signierschlüssel, Release veröffentlichen, Kinderrechner einrichten): Anleitung
[Paket-Repository](../../docs/package-repo.de.md) im Wiki.

Pakete werden **lokal signiert**; auf den Server kommt nur das fertige Repo. Der private Signierschlüssel verlässt
den Bau-Rechner nicht. Alle Skripte laufen ohne `--apply` als Dry-Run.

| Skript | Aufgabe |
|---|---|
| `common.sh` | gemeinsame Einstellungen (`KIDCTL_REPO_HOME`, GPG-Ordner, `--apply`/`run`) |
| `kidctl-repo-key.sh` | Signierschlüssel anlegen/exportieren (eigener GPG-Ordner, Ed25519) |
| `kidctl-repo-build.sh` | Pakete bauen bzw. mit `--ci` aus GitHub Actions holen, signieren, pacman-, APT- und RPM-Repo (`repo/rpm`, `packaging/rpm/rpm-repo.py`) aktualisieren |
| `kidctl-repo-publish.sh` | lokales Repo per rsync auf den Server (`KIDCTL_REPO_TARGET` oder `publish-target`) |
| `kidctl-release.sh` | alles in einem: Lauf abwarten, holen, signieren, veröffentlichen, Repo-Archiv `kidctl-repo-<ver>.tar.zst` (+ `.sha256`, unter `$REPO_HOME/release-assets/`) für das Server-Image erzeugen, GitHub-Release anlegen bzw. fehlende Assets ergänzen |
| `kidctl-dev-release.sh` | Vorab-Version aus `dev` für die Testinstanz: Lauf von `prerelease.yml` holen, signieren, nach `repo-dev` und `publish-target-dev` (siehe `dev/dev-instanz.md`) |
| `kidctl-repo-client.sh` | Kinderrechner: Repo und Schlüssel einrichten (wird mit dem Repo ausgeliefert) |
| `kidctl-repo.asc`, `kidctl-repo.fpr` | öffentlicher Repo-Schlüssel und Fingerabdruck, fest hinterlegt für die Signaturprüfung im Image-Workflow (Test: `dev/tests/test_repo_key.py`) |

`--dev` (`kidctl-repo-build.sh --ci`, `kidctl-repo-publish.sh`, `build.py fetch/sign`): Paketkanal der Testinstanz,
eigenes lokales Repo `repo-dev`, eigenes Ziel.

Lokal bauen geht weiterhin: `kidctl-repo-build.sh --apply` ohne `--ci` (makepkg) und
`packaging/windows/build.py all --apply` (Windows-VM).
