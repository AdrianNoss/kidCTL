<div align="center">
<a href="https://kidctl.de/de/">
<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/img/de/banner-dark.webp">
<img src="docs/img/de/banner-light.webp" alt="KidCTL – Kindersicherung, die zu Hause bleibt: selbst gehostet für Windows und Linux" width="1280">
</picture>
</a>
</div>

# KidCTL

[English](README.md) · **Deutsch**

[![Version](https://img.shields.io/github/v/release/AdrianNoss/kidCTL?label=version)](https://github.com/AdrianNoss/kidCTL/releases) [![License](https://img.shields.io/github/license/AdrianNoss/kidCTL)](LICENSE) [![Tests](https://github.com/AdrianNoss/kidCTL/actions/workflows/tests.yml/badge.svg)](https://github.com/AdrianNoss/kidCTL/actions/workflows/tests.yml) [![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/AdrianNoss/kidCTL/badge)](https://scorecard.dev/viewer/?uri=github.com/AdrianNoss/kidCTL) [![OpenSSF Best Practices](https://www.bestpractices.dev/projects/16981/badge)](https://www.bestpractices.dev/projects/16981) [![Last commit](https://img.shields.io/github/last-commit/AdrianNoss/kidCTL)](https://github.com/AdrianNoss/kidCTL/commits/main) [![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Arch%20%7C%20Debian%2FUbuntu%20%7C%20Fedora%20%7C%20openSUSE-blue)](https://kidctl.de/de/docs/installation/)  
<sub>Scorecard: automatisch geprüft (Konfiguration und Repo-Praktiken, kein Siegel); Best Practices: Selbstauskunft nach den OpenSSF-Kriterien; Sicherheitslücken bitte wie in [SECURITY.de.md](SECURITY.de.md) beschrieben melden.</sub>

Selbst gehostete Kindersicherung für **Windows 10 (22H2) und Windows 11 (ab 23H2)** (x64, Home und Pro) sowie
**Arch Linux, Debian und Ubuntu** (auch Mint, Pop!_OS) sowie **Fedora und openSUSE** (neu – Rückmeldungen
willkommen) **mit KDE Plasma oder GNOME (Wayland)**. Ein zentraler Server
mit Eltern-WebUI (auch als App aufs Handy) steuert einen Root-Agenten auf jedem Kinderrechner. Alle
Daten bleiben auf dem eigenen Server, es gibt keine Cloud und kein Konto bei Dritten.

WebUI, E-Mails, Push-Benachrichtigungen und alles, was das Kind sieht (Benachrichtigungen, Tray-App), gibt es auf
**Deutsch, Englisch und Spanisch**. Eltern wählen ihre Sprache im Profil (Standard: Browsersprache); auf dem
Kinderrechner gilt die Sprache der Desktop-Sitzung.

## Funktionen

- **Bildschirmzeit**:
  - Tageskontingent und Zeitfenster je Wochentag (auch über Mitternacht), Zählung über alle Rechner eines Kindes.
  - Bis zu drei Sperrzeiten am Tag, z. B. Schule oder Abendessen.
  - Warnungen vor Ablauf, danach Abmeldung und Login-Sperre (SDDM, GDM und TTY; Windows: Konto des Kindes
    wird deaktiviert).
  - Ferien und gesetzliche Feiertage (Deutschland, Österreich, Schweiz): eigene Ferienvorlage je Kind, Feiertage
    gelten wie ein wählbarer Wochentag.
  - Zeitkonto: ein Teil der nicht genutzten Minuten gilt an den Folgetagen zusätzlich (Deckel je Tag, Verfall).
  - Aufgaben: Das Kind meldet eine erledigte Aufgabe in der Tray-App, die Eltern bestätigen im Chat und die Minuten
    werden gutgeschrieben (optional auch Spielzeit, Obergrenze je Tag).
  - Vertrauensmodus für Ältere: Ist die Zeit aufgebraucht, gibt es Erinnerungen statt einer Abmeldung, und die Eltern
    bekommen eine Push-Nachricht; Zeitfenster und Sperrzeiten gelten weiter.
  - Funktioniert auch offline mit der zuletzt bekannten Regel.
- **Altersvorlagen**: passende Startwerte beim Anlegen eines Kindes (6–9, 10–12, 13–15, ab 16) für Zeiten, Spiele-Limit,
  Website-Filter und KI; danach frei änderbar.
- **Spiele-Limit**: optional ein eigenes Tageskontingent für Spiele (Steam, Heroic, Lutris, Bottles und Apps der
  Gruppe „Spiele“; unter Windows auch Epic, EA app, GOG Galaxy, Battle.net, Ubisoft Connect und Spiele, die ein Launcher wie
  Wargaming startet); Spiele werden nach einer Vorwarnung geschlossen, der Rest des Rechners bleibt nutzbar.
- **Limits für Programme**: eigenes Tageslimit für ein Programm oder eine Kategorie (Browser, Chat, Musik & Video, KI);
  nach einer Vorwarnung wird das Programm geschlossen, der Rest des Rechners bleibt nutzbar.
- **„Zählt nicht“-Programme**: Lern-Apps oder Office verbrauchen keine Bildschirmzeit, solange nur sie geöffnet sind;
  Browser, Terminals und Launcher lassen sich nicht ausnehmen.
- **Familienpause**: alle Kinder mit einem Knopf gleichzeitig sperren – 30 Minuten, 1 Stunde oder bis zur Freigabe;
  Lernprogramme („Zählt nicht“) können erlaubt bleiben.
- **Anfragen und Chat**: Das Kind fragt in der Tray-App nach mehr Zeit, mehr Spielzeit oder der Freigabe einer
  gesperrten App bzw. Website oder schreibt eine Nachricht; die Eltern antworten per Push auf dem Handy –
  „Dauerhaft erlauben“, „Nur heute“ oder „Ablehnen“.
- **Programm-Whitelist**:
  - Modi „Nur protokollieren“ oder „Sperren“.
  - Katalog der installierten Apps, Flatpak (systemweit), Steam und Heroic, unter Windows Startmenü und Store-Apps.
  - Eigene Programme im Home sind durch noexec blockiert (Windows: Ausführverbot im Benutzerprofil).
- **USB-Datenträger sperren**: Sticks, Festplatten, Speicherkarten, CD/DVD, Abbilder und Handys sind für das Kind
  gesperrt; erlaubte Datenträger (Seriennummer) gelten für die ganze Familie, nur für Dateien. Das Kind kann einen
  gesperrten Datenträger im Chat anfragen.
- **Website-Filter** (DNS):
  - Whitelist mit Dienst-Bundles (YouTube, Wikipedia, Lern-Apps, Microsoft 365, KI-Chatbots) oder Blacklist mit
    Sperrlisten (HaGeZi, OISD, StevenBlack).
  - KI-Chatbots (ChatGPT, Gemini, Claude, Copilot, Character.AI …) mit einem Häkchen sperren.
  - SafeSearch je Kind.
  - DNS-over-HTTPS bzw. DoT der Browser sind gesperrt.
- **Auswertung**: Statistik pro Tag, Programm und Spiel, ein Protokoll gesperrter Programme und
  Domains sowie optional ein wöchentlicher oder monatlicher Nutzungsbericht per E-Mail. Ein Verlauf erlaubter
  Websites wird **nicht** gespeichert.
- **Nintendo Switch** (experimentell): Spielzeit je Profil, gespielte Spiele, Limit und Restzeit der Konsole im Tab
  „Heute“ und in der Statistik des Kindes. Die Switch-Zeit zählt ins Kontingent und ins Spiele-Limit; auf Wunsch
  setzt KidCTL das Tageslimit der Switch auf den Rest des Kindes, auch bei Sperre und außerhalb des Zeitfensters. Über
  die inoffizielle Cloud-Schnittstelle der Nintendo-App ([Anleitung](docs/nintendo.de.md)).
- **Alarme per Push**:
  - Gerät zu lange offline.
  - Schutzmaßnahme manipuliert, z. B. PAM, nftables oder noexec.
- **Weitere Kanäle**: Benachrichtigungen zusätzlich über ntfy, Matrix oder einen eigenen Webhook (mit Signatur), je
  Elternteil und Ereignisgruppe – nur Ereignisart und Link, keine Namen ([Anleitung](docs/notifications.de.md)).
- **Offen gegenüber dem Kind**: Beim ersten Anmelden erklärt die Tray-App, dass der Account von KidCTL
  verwaltet wird und was erfasst wird; das Symbol bleibt sichtbar, einen verdeckten Modus gibt es nicht.
- **Eure Daten**: Export aller Daten einer Familie als ZIP (lesbar, versioniert) und Import auf einem anderen
  KidCTL-Server – auch für den Umzug zwischen Self-Hosting und gehostetem Betrieb.
- **Mehrere Familien** (`KIDCTL_MODE=saas`): Registrierung mit Einladungscode, Abo mit Testphase, Support-Tickets
  und ein Verwaltungsbereich für den Betreiber (Rollen, Protokoll, Suche).
- **Eigenes Erscheinungsbild:** Name, Logo und App-Icon für Weboberfläche, App und Mails, mit „powered by KidCTL“.
  Alle Mails im selben Layout (hell/dunkel, mit Textfassung), Anbieter-Angaben und Impressum in der Fußzeile.
- **Info und Neuigkeiten:** Versionsanzeige mit Links in WebUI und Tray-App; nach einem Server-Update sehen Eltern
  einmalig, was neu ist; Hinweis, wenn eine neuere Version erschienen ist.
- **Newsletter:** Neuigkeiten an alle Familien, die zugestimmt haben – auf Deutsch und Englisch, mit Markdown
  formatiert, mit Vorschau und Abmeldelink.
- **Feature vorschlagen:** Eltern schicken Ideen für neue Funktionen aus dem WebUI per Mail an das Entwicklungsteam
  (`FEATURE_REQUEST_EMAIL`, ohne Eintrag aus); die Mailadresse nur, wenn Rückfragen erlaubt sind.
- **Sicherheit**:
  - Eltern-Login nur mit TOTP (oder Passkey), Rate-Limiting, CSRF-Schutz.
  - Namen, Chat, Protokoll, Statistik und E-Mail-Adressen liegen auf dem Server verschlüsselt (eigener Schlüssel
    je Familie).
  - Signiertes Paket-Repository für Updates (Pacman, APT und RPM); der Windows-Agent aktualisiert sich selbst
    (Ed25519-signiert). Eltern stoßen das Update je Gerät per Knopf in der WebUI an.
  - Fertiges Server-Image (amd64, arm64) mit den signierten Paketen für alle Kinderrechner: Die Kinderrechner
    installieren und aktualisieren direkt vom eigenen Server, ein eigener Bau-Rechner ist nicht nötig.

## Architektur

```
 Parents (browser / PWA)       Child's computer (Arch/Debian/Fedora/openSUSE, Plasma/GNOME)
          │ HTTPS                          ┌──────────────────────────────┐
          ▼                                │ kidctl-agent (root, systemd) │
 ┌──────────────────────┐   WebSocket      │  time · PAM · processes ·    │
 │ Server (FastAPI)     │◄─────────────────┤  Unbound/nftables · noexec   │
 │ Docker behind Traefik│   (outgoing)     └──────────────┬───────────────┘
 │ PostgreSQL · Web Push│                                 │ Unix socket
 │ /repo (packages)     │                  ┌──────────────┴───────────────┐
 └──────────────────────┘                  │ tray app (PySide6, child)    │
                                           └──────────────────────────────┘
```

- **Server**: Python/FastAPI, SQLAlchemy/PostgreSQL, Jinja2. Er liefert auch das signierte
  Paket-Repository (Pacman und APT) und den Windows-Installer aus.
- **Agent**: Python/asyncio als root.
  - Hält als Einziger das Geräte-Token.
  - Setzt alles auf Systemebene durch: logind, PAM, Netlink-Prozessereignisse, Unbound je Kind,
    nftables, systemd-Mounts.
- **Tray-App**: zeigt Restzeit und Chat an. Sie ist rein kosmetisch, ihr Beenden ändert nichts an
  der Durchsetzung.

Unter Windows läuft der Agent als Windows-Dienst (`LocalSystem`), die Tray-App spricht über eine Named Pipe mit ihm.

Grundregel: root, Accounts in `wheel`/`sudo`/`admin` und Windows-Administratoren werden **nie** eingeschränkt.

## Installation

Quellcode: <https://github.com/AdrianNoss/kidCTL>

Anleitungen: **[Wiki](https://kidctl.de/de/docs/)** (Quelle: [`docs/`](docs/installation.de.md)).
Schritt für Schritt in der **[Installationsanleitung](https://kidctl.de/de/docs/installation/)**:
Server, Kinderrechner und WebUI.

### Schnellstart

Der Server kommt als fertiges Image (`ghcr.io/adriannoss/kidctl`, amd64 und arm64) mit den von kidCTL signierten
Paketen für alle Kinderrechner – kein eigener Bau, kein eigener Schlüssel. Voraussetzung: Docker Compose ab 2.24 und
Traefik. Die 5 Schritte im Detail: **[Schnellstart](https://kidctl.de/de/docs/installation/#schnellstart-in-5-schritten)**.

```bash
# Server: docker-compose.yml, docker-compose.image.yml und .env.example holen, .env füllen
# (SECRET_KEY, KIDCTL_MASTER_KEY, POSTGRES_PASSWORD, BASE_URL, KIDCTL_HOST), dazu in .env:
COMPOSE_FILE=docker-compose.yml:docker-compose.image.yml
KIDCTL_IMAGE=ghcr.io/adriannoss/kidctl:<Version>
docker compose pull && docker compose up -d
docker compose exec kidctl python -m app.cli create-parent

# Kinderrechner (Repo vom eigenen Server einrichten: kidctl-repo-client.sh, siehe Wiki)
sudo pacman -S kidctl kidctl-plasma   # bzw. kidctl-gnome (bei beiden Desktops beide)
sudo apt install kidctl kidctl-gnome  # Debian/Ubuntu (bzw. kidctl-plasma)
sudo dnf install kidctl               # Fedora
sudo zypper install kidctl kidctl-plasma  # openSUSE
sudo kidctl enroll https://kids.example.org <PAIRING-CODE>
sudo systemctl enable --now kidctl-agent.service
```

Windows-Kinderrechner (als Administrator): `KidCTL-Setup-<Version>.exe` von `https://kids.example.org/repo/windows/`
oder aus den [GitHub-Releases](https://github.com/AdrianNoss/kidCTL/releases) herunterladen, ausführen,
Server-Adresse und Kopplungscode eintragen. Der Installer ist noch nicht signiert, SmartScreen fragt einmal nach
(„Weitere Informationen“ → „Trotzdem ausführen“). Details: [Kinderrechner (Windows)](https://kidctl.de/de/docs/child-windows/).

Danach die Rechner gegen physischen Zugriff härten: **[Härtung](https://kidctl.de/de/docs/hardening/)**.

Was sich in welcher Version geändert hat, steht im [Changelog](CHANGELOG.de.md) (auch auf der
[Projektseite](https://kidctl.de/de/changelog/)).

## Grenzen

- Linux: nur KDE Plasma und GNOME auf Wayland. Andere Desktops und X11 werden nicht unterstützt.
  Debian/Ubuntu, Fedora und openSUSE nur amd64.
- Unter GNOME keine automatische Anmeldung (GDM) für Kinder – bei Login-Sperre bliebe der Bildschirm schwarz.
- Kein Schutz gegen physischen Zugriff ohne Härtung, also gegen Live-USB oder Bootmenü.
- Keine Leerlauferkennung. Kein `flatpak --user`. Steam ist nur als Ganzes steuerbar.
- VPNs werden nicht aktiv erkannt.
- Windows:
  - Nur x64 (kein ARM).
  - Kein eigener Hinweis auf dem Anmeldebildschirm – Windows blendet das deaktivierte Konto aus.
  - Der Website-Filter gilt für den ganzen Rechner und folgt dem Kind, das vorne angemeldet ist (auch für Dienste
    und andere Benutzer im Hintergrund). Windows-Infrastruktur (Update, Defender, SmartScreen …) ist immer erlaubt.
  - Vorwarn-Fenster erscheinen nicht über Spielen im exklusiven Vollbild (die Abmeldung erfolgt trotzdem).
  - Bei aktiver Programmkontrolle kann das Kind nichts selbst installieren.
  - Installer ohne Code-Signatur: SmartScreen-Warnung, mögliche Fehlalarme in Defender.

Die vollständige Liste steht in den Anleitungen: [Grenzen und bekannte Lücken](https://kidctl.de/de/docs/limitations/)
(Quelle [`docs/limitations.de.md`](docs/limitations.de.md)).

## Repository-Struktur

| Pfad | Inhalt |
|---|---|
| `server/` | FastAPI-App, Templates, PWA, Dockerfile, Tests |
| `agent/` | Root-Agent (`kidctl_agent`), Tests |
| `tray/` | Tray-App (`kidctl_tray`) |
| `common/` | Gemeinsames, versioniertes Protokoll (`kidctl_common`) |
| `packaging/arch/` | PKGBUILD, systemd-Units, Install-Skript |
| `packaging/pam`, `dns`, `mounts`, `sddm`, `gnome` | Login-Sperre, DNS-Filter und Browser-Policies, noexec, Anmeldebildschirm, GNOME-Anpassungen |
| `packaging/repo/`, `debian`, `rpm`, `windows` | Skripte für das signierte Paket-Repository, `.deb`-Bau für Debian/Ubuntu, RPM-Bau für Fedora/openSUSE (mit SELinux-Modul), Windows-Installer |
| `website/` | Projektseite (Hugo) |
| `dev/` | Entwicklungsserver, WebUI-Testskript, Screenshots, Doku-Check, Test-VM (QEMU/KVM) |
| `docs/` | Anleitungen (Quelle des Wikis, Deutsch `.de.md` und Englisch `.md`) |
| `spec.md` | Lebende Spezifikation mit internem Entwicklungsprotokoll |
| `CHANGELOG.de.md` | Öffentlicher Changelog je Version (Englisch: `CHANGELOG.md`) |

## Entwicklung

```bash
dev/devserver.sh                 # lokaler Server auf 127.0.0.1:8000 (Testaccount wird angelegt)

# Tests (venv: pip install --require-hashes -r .github/requirements/tests.txt)
python dev/check_docs_parity.py  # Doku Deutsch/Englisch gleich
cd server && python -m pytest -q tests
cd agent  && python -m pytest -q tests
cd tray   && QT_QPA_PLATFORM=offscreen python -m pytest -q tests
```

Systemnahe Teile wie PAM, nftables und Mounts **nie auf dem Entwicklungsrechner** scharf schalten,
sondern in der Test-VM ausprobieren: [`dev/vm/README.md`](dev/vm/README.md). Änderungen werden
zuerst in `spec.md` beschrieben und im Changelog datiert. Konventionen stehen in
[`CLAUDE.md`](CLAUDE.md). Spezifikation, Konventionen und Code-Kommentare sind deutsch; die Anleitungen in
`docs/` und dieses README gibt es auf Deutsch (Quelle) und Englisch mit gleichem Inhalt. Übersetzungen der
Oberfläche liegen in `server/app/locale/en.po`, `agent/kidctl_agent/locale/en.po` und
`tray/kidctl_tray/locale/en.po`; Tests prüfen, dass jeder markierte Text übersetzt ist.

Wie man beiträgt (Issue, Pull Request, Testpflicht): [Mitmachen](CONTRIBUTING.de.md).

## Wie kidCTL entsteht

KidCTL wird von Adrian Noss **mit Hilfe von KI entwickelt**: Den größten Teil von Code, Tests, Übersetzungen und
Anleitungen schreibt [Claude Code](https://claude.com/claude-code) (Anthropic). Adrian legt fest, was kidCTL können
soll, testet auf echten Geräten und gibt jede Version frei; Veröffentlichen, Signieren und den Betrieb der Server macht
nur er. Die KI arbeitet ausschließlich mit Testdaten.

Feste Regeln halten das verlässlich: Jede Änderung steht zuerst in [`spec.md`](spec.md) und wird dort mit Datum und
Testvermerk festgehalten; keine Funktion ohne automatische Tests; Systemnahes zuerst in Test-VMs; CodeQL, OpenSSF
Scorecard und ein monatlicher Web-Scan prüfen mit. Die Arbeitsanweisungen für die KI stehen offen in
[`CLAUDE.md`](CLAUDE.md). kidCTL selbst nutzt keine KI und schickt nichts an KI-Dienste. Ein unabhängiges
Sicherheits-Audit durch Menschen gibt es noch nicht. Mehr: [So entsteht kidCTL](https://kidctl.de/de/how-kidctl-is-built/).

## Sicherheit

Sicherheitslücken bitte **vertraulich** melden (GitHub „Report a vulnerability“ oder security@kidctl.de), nie als
öffentliches Issue: [Sicherheitsrichtlinie](SECURITY.de.md).

## Code-Signatur

Die Windows-Installer sind derzeit **nicht signiert**, Windows SmartScreen fragt deshalb beim ersten
Start nach. Sie werden von GitHub Actions aus diesem Repository gebaut; jedes Release nennt die SHA-256
des Installers und verlinkt den Bau-Lauf. Ablauf und Verantwortliche: [Code-Signatur](docs/code-signing.de.md).

## Datenschutz

KidCTL spricht nur mit dem selbst betriebenen KidCTL-Server – keine Telemetrie, keine Verbindung zu den
Entwicklern oder Dritten. Einzige Ausnahme ist die tägliche Versionsabfrage des Servers bei kidctl.de, ohne
Kennungen und abschaltbar (`UPDATE_CHECK=0`). Siehe [Datenschutzhinweis](docs/code-signing.de.md#datenschutz).

## ☕ kidCTL unterstützen

kidCTL ist ein Freizeitprojekt. Es entsteht abends am Küchentisch, aus dem Wunsch heraus, Kindern einen gesunden
Umgang mit Bildschirmzeit zu ermöglichen, ohne dafür Daten an große Konzerne abzugeben.

kidCTL ist und bleibt für den Einsatz zu Hause kostenlos. Wenn es dir den Familienalltag ein bisschen leichter macht,
freue ich mich über einen Kaffee. Jede Unterstützung hilft, Serverkosten zu decken, neue Funktionen umzusetzen und das
Projekt langfristig am Leben zu halten.

[💚 GitHub Sponsors](https://github.com/sponsors/AdrianNoss) · [☕ Ko-fi](https://ko-fi.com/kidctl)

Danke, dass du kidCTL nutzt. Auch ein ⭐ auf GitHub oder ein Bugreport hilft sehr!

## Lizenz

[GNU Affero General Public License v3.0 oder neuer](LICENSE) (AGPL-3.0-or-later). Wer einen veränderten
Server für andere betreibt, muss ihnen den Quelltext anbieten; dazu `SOURCE_URL` auf den eigenen Fork
setzen, dann zeigt der Link „Quellcode“ in der Weboberfläche dorthin.

Copyright © 2026 Adrian Noss
