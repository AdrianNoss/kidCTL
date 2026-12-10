# Release-Checkliste

Vor jedem Release abarbeiten (Regeln: `spec.md`, Abschnitt „Releaseplan“). Release, Signatur und Deploy macht Adrian.
Bei einem Sicherheits-Fix gelten nur die mit **(immer)** markierten Punkte – nicht auf Freeze oder Testfamilien warten.

## Art und Zeitpunkt

- [ ] Art festgelegt: Funktions-Release (Minor, Quartalsfenster) · Fehlerbehebung (Patch, nur Fehler) ·
      Sicherheits-Fix (Patch, sofort) **(immer)**
- [ ] Funktions-Release: Feature-Freeze seit ≥ 2 Wochen; seit ≥ 1 Woche bei Testfamilien auf dem Vorab-Stand ohne
      offenen schweren Fehler
- [ ] Nur Funktionen aus der Roadmap enthalten

## Prüfungen

- [ ] Server-Tests grün (CI `tests.yml` auf dem Release-Stand, lokal gegen PostgreSQL) **(immer)**
- [ ] Agent-/Tray-Tests grün **(immer)**
- [ ] Sicherheits-Tiefenscan ohne offene Funde ≥ High (Code Scanning; Release-Sperre in `release.yml`) **(immer)**
- [ ] Migrationen gegen synthetische Alt-Schema-Datenbank geprüft, `alembic check` ohne Änderungen
- [ ] Upgrade von der Vorversion getestet (Server und mindestens ein Linux- und ein Windows-Kinderrechner)
- [ ] VM-Test Linux (`dev/vm/`: Arch, Debian/Ubuntu, Fedora/openSUSE je nach Änderung) und Windows
- [ ] Vorab-Stand auf `dev.kidctl.de` von Adrian abgenommen
- [ ] Bei Änderungen an Dockerfile, `image.yml`, `kidctl-release.sh` oder Repo-Pfaden: `dev/image-smoke.sh` grün
      (lokal mit Wegwerfschlüssel, Stufe 5D) **(immer)**

## Texte und Doku

- [ ] Version erhöht (`packaging/arch/PKGBUILD`, `agent/kidctl_agent/__init__.py`, Release Notes – siehe
      Wiki „Updates“) **(immer)**
- [ ] `CHANGELOG.md`/`CHANGELOG.de.md` und `server/app/release_notes.py` ergänzt **(immer)**
- [ ] News laut `CLAUDE.md` (neue Minor-Version oder sicherheitsrelevanter Patch), DE und EN
- [ ] Roadmap: erledigte Einträge auf `done` mit Version, Zielquartale der übrigen geprüft
- [ ] README/Website-Funktionsliste bei neuen sichtbaren Funktionen nachgezogen
- [ ] Screenshots bei UI-Änderung (`dev/screenshots.py`, Windows: `dev/winshots.py`)
- [ ] `python dev/check_docs_parity.py` und `cd website && hugo --minify` ohne Fehler **(immer)**
- [ ] Sicherheits-Fix: Text für das GitHub Security Advisory vorbereitet, Security-News mit Link aufs Advisory

## Veröffentlichen (Adrian)

- [ ] `dev` per Pull Request nach `main` (bzw. Sicherheits-Fix per PR nach `main`, danach nach `dev`) **(immer)**
- [ ] `packaging/repo/kidctl-release.sh` erst als Probelauf, dann `--apply` **(immer)**
- [ ] Image-Workflow `image.yml` abwarten (startet mit dem veröffentlichten Release) und das Environment `release`
      freigeben; Lauf grün (Signaturprüfung, Smoke-Test, Push, Attestierung, Trivy) **(immer)**
- [ ] Nur beim ersten Image: GHCR-Paket `kidctl` in den Paket-Einstellungen auf **public** stellen und mit dem
      Repository verknüpfen
- [ ] Gezogenes Image prüfen (Stufe 5E, Claude Code): `docker pull ghcr.io/adriannoss/kidctl:<ver>` ohne Login
      (amd64 und arm64), `gh attestation verify oci://ghcr.io/adriannoss/kidctl:<ver> --repo AdrianNoss/kidCTL`,
      `dev/image-smoke.sh ghcr.io/adriannoss/kidctl:<ver> --parts AB`; Ergebnis in `dev/planung/`. Bei Fehler:
      Release-Hinweis, `latest` zurück auf die Vorversion, Fix als Patch **(immer)**
- [ ] Prod-Server aktualisiert, Projektseite zeigt die neue Version **(immer)**
