---
title: "Fertiges Server-Image: kidCTL in 5 Minuten starten"
date: 2026-12-10
draft: true
# version: "X.Y.0" – setzt Adrian beim Übergang nach main, dann auch Dateiname/Datum anpassen und draft entfernen
summary: "Der kidCTL-Server kommt jetzt als fertiges Docker-Image für amd64 und arm64 – mit den signierten Paketen für alle Kinderrechner. Kein Bau-Rechner, kein eigener Schlüssel."
---

- **Fertiges Image:** Zu jedem Release gibt es den Server als Container-Image (`ghcr.io/adriannoss/kidctl`) für
  amd64 und arm64. Dateien holen, `.env` füllen, `docker compose pull` und `up -d` – fertig. Die Schritte stehen im
  [Schnellstart](/de/docs/installation/#schnellstart-in-5-schritten).
- **Pakete für die Kinderrechner inklusive:** Das Image enthält die signierten Pakete für Arch, Debian, Ubuntu,
  Fedora, openSUSE und den Windows-Installer. Die Kinderrechner installieren und aktualisieren direkt von deinem
  Server; ein eigener Bau-Rechner und ein eigener Schlüssel sind nicht mehr nötig.
- **Nachprüfbar:** Die Pakete signiert Adrian lokal, die Kinderrechner prüfen die Signatur selbst – der Server ist nur
  der Transportweg. Den Fingerabdruck und alles Weitere erklärt
  [Wer signiert die Pakete?](/de/docs/code-signing/#wer-signiert-die-pakete); die Herkunft des Images lässt sich mit
  `gh attestation verify` prüfen.
- **Updates:** Version in `.env` erhöhen, `docker compose pull` und `docker compose up -d`. Wer lieber selbst baut
  oder ein [eigenes Paket-Repository](/de/docs/package-repo/) betreibt, kann das weiterhin tun.

arm64 ist bisher nur unter Emulation getestet, noch nicht auf echter ARM-Hardware – Rückmeldungen sind willkommen.
Danke an Catriel Müller für den Anstoß und den ersten Entwurf.
