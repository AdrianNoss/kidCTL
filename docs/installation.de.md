# Installation

Vollständige Einrichtung von KidCTL. Die Reihenfolge ist wichtig, weil jeder Teil auf dem vorherigen
aufbaut:

1. **[Server](server.de.md)**: Eltern-WebUI, Agent-API und die signierten Pakete für die Kinderrechner
   (fertiges Image, Docker hinter Traefik) – Kurzfassung im [Schnellstart](#schnellstart-in-5-schritten)
2. **Kinderrechner**: Paket installieren, koppeln, Benutzer zuordnen – [Linux](child-linux.de.md) bzw.
   [Windows](child-windows.de.md)
3. **[Einstellungen](webui.de.md)** im WebUI
4. **[Härtung](hardening.de.md)** gegen physischen Zugriff

Ein [eigenes Paket-Repository](package-repo.de.md) (selbst gebaut und mit eigenem Schlüssel signiert) ist optional
und nur für Fortgeschrittene nötig.

In den Beispielen steht `kids.example.org` für die eigene Subdomain.

## Schnellstart in 5 Schritten

Voraussetzung: Linux mit Docker Compose ab 2.24 und ein laufender Traefik (siehe
[Voraussetzungen](#voraussetzungen)). Das fertige Image enthält den Server und die von kidCTL signierten Pakete
für alle Kinderrechner; ein Bau-Rechner ist nicht nötig.

1. **Ordner anlegen:**

   ```bash
   sudo mkdir -p /srv/kidctl/data && cd /srv/kidctl
   sudo chown 10001:10001 data
   ```

2. **Dateien holen** (`docker-compose.yml`, `docker-compose.image.yml`, `.env.example`):

   ```bash
   for f in docker-compose.yml docker-compose.image.yml .env.example; do
     sudo curl -fsSLO https://raw.githubusercontent.com/AdrianNoss/kidCTL/main/$f
   done
   sudo cp .env.example .env
   ```

3. **`.env` füllen:** `SECRET_KEY`, `POSTGRES_PASSWORD`, `BASE_URL=https://kids.example.org`,
   `KIDCTL_HOST=kids.example.org` und das Image mit fester Version:

   ```bash
   COMPOSE_FILE=docker-compose.yml:docker-compose.image.yml
   KIDCTL_IMAGE=ghcr.io/adriannoss/kidctl:<Version>
   ```

   Dann `KIDCTL_MASTER_KEY` erzeugen und eintragen (`docker compose run --rm kidctl python -m app.cli master-key`)
   und, falls das Traefik-Netz nicht `traefik` heißt, den Namen in `docker-compose.yml` anpassen. Alle Variablen:
   [Server](server.de.md#konfiguration-env).

4. **Starten:**

   ```bash
   docker compose pull
   docker compose up -d
   ```

5. **Erstes Konto anlegen** und den QR-Code mit der Authenticator-App scannen:

   ```bash
   docker compose exec kidctl python -m app.cli create-parent
   ```

Danach unter `https://kids.example.org` anmelden und die Kinderrechner einrichten. Updates: `<Version>` in `.env`
erhöhen, dann `docker compose pull` und `docker compose up -d`. Details zum Image, zu Updates und zur Prüfung der
Herkunft: [Fertiges Image](server.de.md#fertiges-image-ghcr).

## Voraussetzungen

| Komponente | Voraussetzung |
|---|---|
| Server | Linux (amd64 oder arm64) mit Docker + Docker Compose ab 2.24, laufender **Traefik** mit certresolver `letsencrypt` und Middleware `secHeaders@file`, DNS-Eintrag für die Subdomain |
| Bau-Rechner (nur für ein [eigenes Repository](package-repo.de.md)) | Arch Linux mit `base-devel`, `git`, `gnupg`, `rsync`, SSH-Zugang zum Server; für Fedora/openSUSE zusätzlich `rpm-tools` und `createrepo_c` |
| Kinderrechner (Linux) | **Arch Linux** mit KDE Plasma (SDDM) und/oder GNOME (GDM), jeweils unter Wayland, oder **Debian 13, Ubuntu 24.04/26.04 und darauf aufbauend** (Kubuntu, Linux Mint, Pop!_OS) mit GNOME oder Plasma; 64-Bit-PCs (amd64), Internetzugang, ein Admin-Account mit `sudo` – siehe [Kinderrechner (Linux)](child-linux.de.md) |
| Kinderrechner (Fedora, openSUSE) | **Fedora 44/45** (KDE-Edition oder Workstation mit GNOME) oder **openSUSE Tumbleweed / Leap 16** (KDE Plasma; mit GNOME ohne Tray-Symbol), SELinux bleibt aktiv; 64-Bit-PCs (amd64), Internetzugang, ein Admin-Account mit `sudo`. Neu und bisher nur in Test-VMs geprüft – siehe [Kinderrechner (Linux)](child-linux.de.md) |
| Kinderrechner (Windows) | **Windows 10 22H2 / Windows 11 ab 23H2** (Home oder Pro, x64, kein ARM) mit einem Administratorkonto und Internetzugang – siehe [Kinderrechner (Windows)](child-windows.de.md) |
| Eltern | Smartphone mit Authenticator-App (TOTP, z. B. Aegis, Google Authenticator) |

## Härtung

Ohne Härtung lässt sich jede Software-Sperre per USB-Stick oder Bootmenü umgehen. Mindestens
root sperren und Firmware- sowie Bootloader-Passwort setzen: [Härtung](hardening.de.md).

## Betrieb

- [Updates](updates.de.md)
- [Backup und Wiederherstellung](backup.de.md)
- [Aufbewahrung](retention.de.md)
- [Umstieg auf PostgreSQL (einmalig)](postgresql-migration.de.md)
- [Deinstallation (Kinderrechner)](uninstall.de.md)
- [Spiele (Steam, Heroic)](games.de.md)
