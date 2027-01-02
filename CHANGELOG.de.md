# Changelog

Alle Änderungen an kidCTL, die für Eltern und Self-Hoster sichtbar sind, neueste Version zuerst. Bereiche:
**Server** (Server und Eltern-WebUI), **Linux** und **Windows** (Agent auf dem Kinderrechner), **Tray** (App des
Kindes). Sicherheitsfixes stehen hier erst, wenn das zugehörige Security Advisory veröffentlicht ist.

## Unreleased

### Features

- **Server:** Familienpause auf der Übersicht: alle Kinder gleichzeitig sperren – 30 Minuten, 1 Stunde oder bis zur
  Freigabe; Einzelsperren bleiben davon unberührt.
- **Linux:** In der Familienpause können „Zählt nicht“-Programme erlaubt bleiben: Das Kind bleibt angemeldet, alles
  andere wird geschlossen, die Bildschirmzeit steht (Agent ab 0.54, ältere sperren ganz).
- **Windows:** In der Familienpause können „Zählt nicht“-Programme erlaubt bleiben, wie unter Linux.
- **Tray:** Zeigt die laufende Familienpause und ihr Ende.
- **Server:** KI-Chatbots (ChatGPT, Gemini, Claude, Copilot, Character.AI und weitere) lassen sich im Website-Filter
  gesammelt sperren oder – ohne Begleiter-Bots – freigeben; KI-Programme stehen in der Programmliste in der Gruppe „KI“.
- **Server:** Altersvorlagen beim Anlegen eines Kindes (6–9, 10–12, 13–15, ab 16): Startwerte für Bildschirmzeit,
  Zeitfenster, Spiele-Limit, Website-Filter und KI, danach frei änderbar; ohne Vorlage bleibt es bei den bisherigen Werten.
- **Linux:** Limit für die neue Kategorie „KI“ (ChatGPT, Claude, LM Studio und weitere); 0 Minuten = gesperrt.
- **Windows:** Limit für die neue Kategorie „KI“ (ChatGPT, Claude, Copilot und weitere); 0 Minuten = gesperrt.

### Fixes

- **Server:** Bleibt nach einem Neustart erreichbar, wenn sich viele Geräte gleichzeitig wieder verbinden.
- **Linux:** Verbindet sich nach einem Server-Neustart innerhalb einer Minute zeitversetzt neu.
- **Windows:** Verbindet sich nach einem Server-Neustart innerhalb einer Minute zeitversetzt neu, wie unter Linux.
- **Linux:** Website-Filter startet auch, wenn sein bisheriger Port auf dem Gerät belegt ist (Kind ohne Internet).
- **Server:** Chat leeren und gleichzeitiges Bestätigen hebeln die Tages-Obergrenze für Aufgaben nicht mehr aus.
- **Server:** Im Chat erlaubte USB-Datenträger gelten sofort auf allen Geräten der Familie.
- **Server:** Familien-Import nimmt größere Exporte an; ist ein Export dafür zu groß, steht das vor dem Herunterladen da.
- **Server:** Nintendo-Switch: kein kurzer Netzwerkfehler mehr nach einer Änderung; mehrere Familien werden gleichzeitig
  abgerufen.
- **Server:** Ein Newsletter wird nach einem Server-Neustart weiter verschickt, statt auf „wird gesendet“ zu hängen.
- **Server:** Das Server-Log enthält keine vollständigen E-Mail-Adressen und keine Betreffzeilen mehr.

## 0.53.3 – 2027-01-01

### Fixes

- **Sicherheit:** **Linux**/**Windows:** Ein Kind konnte die Durchsetzung von Limits und unter Linux die Zeitzählung
  verzögern
  ([GHSA-8243-9hqj-rprm](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-8243-9hqj-rprm)).
- **Sicherheit:** **Server:** Zieladressen von Push-Abos wurden nicht geprüft
  ([GHSA-gm7m-h3wg-m7p8](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-gm7m-h3wg-m7p8)).
- **Server:** Push-Benachrichtigungen: höchstens 10 Geräte je Elternteil; beim elften entfällt das älteste.

## 0.53.2 – 2026-12-31

### Fixes

- **Sicherheit:** **Linux:** Update auf Knopfdruck unter Arch Linux nahm ältere signierte Versionen an
  ([GHSA-222q-h344-ffmh](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-222q-h344-ffmh)).
- **Sicherheit:** **Linux:** Einschränkungen ließen sich auf Systemkonten anwenden
  ([GHSA-g6pj-r5f6-jprc](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-g6pj-r5f6-jprc)).
- **Sicherheit:** **Linux:** Ungeprüfte Seriennummern in der USB-Sperrliste
  ([GHSA-9v42-qmvf-gfjm](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9v42-qmvf-gfjm)).
- **Server:** Aktualisierte Abhängigkeiten (Dependabot).

## 0.53.1 – 2026-12-15

### Features

- **Server:** Spanisch als dritte Sprache: „Español“ im Profil und im Umschalter, WebUI, E-Mails und Push auf
  Spanisch; fehlende Texte erscheinen auf Englisch.
- **Linux:** Agent, Tray-App und Sperrtext beim Login auf Spanisch, wenn die Desktop-Sitzung des Kindes spanisch ist
  (auch Regionalvarianten wie `es-AR` oder `es-419`).
- **Windows:** Agent und Tray-App auf Spanisch, wenn Windows auf Spanisch läuft.

### Fixes

- **Windows:** Hinweise des Agenten (Restzeit, Sperre, Nachrichten, Knopf „Verlängerung anfordern“) erscheinen in der
  Sprache des Kindes statt immer auf Deutsch.
- **Linux:** Der Knopf „Verlängerung anfordern“ in den Restzeit-Warnungen erscheint in der Sprache des Kindes statt
  immer auf Deutsch.

## 0.53.0 – 2026-12-10

### Features

- **Server:** Fertiges Server-Image für `linux/amd64` und `linux/arm64` zu jedem Release (`ghcr.io/adriannoss/kidctl`),
  mit den signierten Paketen für alle Kinderrechner (Pacman, APT, RPM, Windows-Installer): Der eigene Server liefert sie
  aus, ein Bau-Rechner ist nicht mehr nötig. Einbinden über `docker-compose.image.yml`, Update mit `docker compose
  pull` und `up -d`, Herkunft prüfbar mit `gh attestation verify`. Danke an Catriel Müller.

## 0.52.1 – 2026-12-09

### Fixes

- **Server:** Das Docker-Image spielt beim Bauen aktuelle Debian-Sicherheitsupdates ein (z. B. OpenSSL), auch wenn das Python-Basis-Image sie noch nicht enthält.
- **Server:** Seiten mit zu großen Zahlen in der Adresse (z. B. `/children/99999999999999999999`) antworten mit „Nicht gefunden“ statt mit einem Serverfehler.
- **Server:** Das Docker-Image enthält kein pip mehr (wird zur Laufzeit nicht gebraucht), und alle Antworten tragen den Schutz-Header `X-Content-Type-Options: nosniff`.

## 0.52.0 – 2026-12-07

### Features

- **Server:** Benachrichtigungen zusätzlich über ntfy, Matrix oder einen eigenen Webhook, je Elternteil unter
  *Einstellungen → Benachrichtigungen*.
- **Server:** Öffentlicher Changelog auf der Projektseite; der Reiter *Info* und der Hinweis „Neu in Version …“
  verlinken „Alle Änderungen“.
- **Linux:** Kinderrechner mit Fedora 44/45 (KDE, Workstation) und openSUSE Tumbleweed/Leap 16 (neu – Rückmeldungen
  willkommen): RPM-Pakete aus dem eigenen signierten Repository, SELinux bleibt im Modus Enforcing.

### Fixes

- **Linux:** Beim Entfernen von kidctl bleibt `/var/tmp` nicht mehr ohne Ausführrechte, wenn der Paketmanager es
  gerade nutzt.

## 0.51.0 – 2026-12-06

Die Version 0.50 wurde nicht einzeln veröffentlicht; ihre Änderungen sind hier enthalten.

### Features

- **Server:** Aufgaben: Eltern legen Aufgaben an, bestätigen erledigte Aufgaben und schreiben dafür Zeit gut, mit
  Obergrenze und Verfall.
- **Tray:** Das Kind meldet erledigte Aufgaben über die Tray-App und wird über die Bestätigung benachrichtigt.
- **Server:** Vertrauensmodus je Kind: Kontingent und Limits warnen nur, statt abzumelden; Eltern bekommen eine
  Push-Nachricht, eine Notbremse bleibt.
- **Server:** USB-Datenträger je Kind sperren; erlaubte Geräte je Familie, Anfrage des Kindes über den Chat.
- **Linux:** USB-Massenspeicher sind für gesperrte Kinder blockiert; erlaubte Geräte nur für Dateien.
- **Windows:** USB-Massenspeicher sind für gesperrte Kinder blockiert, mit Hinweis und „Freigabe anfragen“.
- **Server:** Nintendo Switch (experimentell): Die Switch-Zeit zählt ins Kontingent, ins Spiele-Limit und ins
  Zeitkonto; auf Wunsch setzt kidCTL Limit und Sperre der Konsole.
- **Server:** Die Einstellungen sind in Reiter aufgeteilt: Familie, Benachrichtigungen, Konto & Daten, Info.
- **Server:** Links zur Unterstützung des Projekts (GitHub Sponsors, Ko-fi) in der WebUI und ausgewählten Mails;
  abschaltbar mit `KIDCTL_SUPPORT_LINKS`.

### Fixes

- **Linux:** Kein Fehlalarm der Integritätsprüfung, während der GNOME-Bildschirm gesperrt ist.
- **Tray:** Unter Windows sind deaktivierte Hauptknöpfe grau.
- **Server:** Statuskennzeichen (Pills) sind mittig ausgerichtet.
- **Server:** Aktualisierte Abhängigkeiten (Dependabot).

## 0.49.0 – 2026-11-30

### Features

- **Server:** Nintendo Switch (experimentell, nur Anzeige): Spielzeit, Spiele und Restzeit der Switch unter
  „Heute“ und in der Statistik; die Konsolen stehen in der Geräteübersicht.
- **Server:** „Feature vorschlagen“: Eltern schicken Ideen für neue Funktionen direkt aus der WebUI.

### Fixes

- **Server:** Nintendo-Einrichtung: Knopf „Neuen Link erzeugen“, wenn der Login-Link schon verbraucht ist.
- **Server:** Nintendo: neuere Bibliothek, weil Nintendo die alte App-Kennung ablehnte.
- **Server:** Nintendo: „Neue Spielzeit zuletzt“ und „Abgerufen“ statt eines veralteten „Stand“.

## 0.48.0 – 2026-11-26

### Features

- **Server:** Limit je Programm oder Kategorie (Browser, Chat, Musik & Video), bis zu 20 je Kind, über alle Geräte
  gezählt (Agent ab 0.48).
- **Server:** „Zählt nicht“: Ausgewählte Lern- und Office-Programme verbrauchen keine Bildschirmzeit (Agent ab 0.48).
- **Server:** Zeitkonto: Nicht genutzte Minuten lassen sich teilweise auf die Folgetage übertragen.
- **Linux:** Programme auf USB-Sticks und externen Datenträgern lassen sich nicht freigeben.
- **Windows:** Programme auf USB-Sticks und externen Datenträgern lassen sich nicht freigeben.
- **Server:** „Gerät koppeln“ verlinkt direkt den neuesten Windows-Installer; Sperrzeiten sind einklappbar; eigene
  Domainlisten fassen bis zu 1 000 Einträge.

### Fixes

- **Server:** `cli master-key` und `cli vapid-keys` laufen auch mit noch unvollständiger `.env`.
- **Server:** Speichern-Knöpfe in den Einstellungen sind einheitlich ausgerichtet.

## 0.47.0 – 2026-11-23

### Features

- **Server:** Ferien und Feiertage: Ferienzeiträume je Familie, Ferienvorlage je Kind, gesetzliche Feiertage für
  Deutschland, Österreich und die Schweiz ohne externen Abruf.
- **Server:** Bis zu drei Sperrzeiten je Tag und erlaubte Zeit über Mitternacht bis 06:00 (Agent ab 0.47,
  Protokoll 2).
- **Linux:** Spiele aus Lutris und Bottles werden mit ihrem Namen erkannt.
- **Tray:** Hinweis, wenn der Server eine Nachricht wegen zu vieler Nachrichten in kurzer Zeit verwirft.

## 0.46.1 – 2026-11-23

### Fixes

- **Linux:** `noexec` auf Home- und Spieleordnern gilt nur noch im Modus „Sperren“; im Modus „Nur protokollieren“
  starten Programme von dort wieder.
- **Server:** Aktualisierte Abhängigkeiten (Dependabot).

## 0.46.0 – 2026-11-22

### Features

- **Server:** Update per Knopf auf der Geräteseite (einmalig muss jeder Rechner von Hand auf 0.46 gebracht werden).
- **Linux:** Der Agent installiert Updates auf Anforderung, nur kidCTL-Pakete aus der signierten Quelle.
- **Windows:** Der Agent installiert Updates auf Anforderung, nur signierte kidCTL-Installer.
- **Server:** Info-Abschnitt mit Version, Release-Datum und Links; Hinweis auf neuere Versionen (`UPDATE_CHECK`).
- **Server:** Nach einem Update zeigt die Übersicht einmalig, was neu ist.
- **Tray:** Menüpunkt „Info“ mit der installierten Version.

## 0.45.2 – 2026-11-22

### Features

- **Server:** Die Programmliste eines Kindes zeigt Kacheln, Spiele stehen gesammelt unter „Spiele“.
- **Tray:** Unter Windows zeigen Fenster und Dialoge das KidCTL-Symbol in Titel- und Taskleiste.

### Fixes

- **Sicherheit:** **Linux:** Bei eingeschaltetem SafeSearch konnte eine gesperrte Domain erreichbar sein
  ([GHSA-6gh6-9rhc-2x2w](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-6gh6-9rhc-2x2w)).
- **Windows:** Eigene Sperren gelten auch für Namen, die SafeSearch umschreibt.
- **Server:** Die Knöpfe der Rechnungsansicht sind sauber ausgerichtet.

## 0.45.1 – 2026-11-22

### Features

- **Server:** Geräte lassen sich in der Eltern-WebUI entfernen.

### Fixes

- **Linux:** Keine Benachrichtigungsflut mit dem ganzen Chatverlauf bei neuer Zuordnung; offline getroffene
  Entscheidungen werden beim Abgleich nachgeholt.
- **Windows:** Keine Benachrichtigungsflut mit dem ganzen Chatverlauf bei neuer Zuordnung; offline getroffene
  Entscheidungen werden beim Abgleich nachgeholt.
- **Windows:** Spiele aus Battle.net, EA app und Ubisoft Connect starten ohne zusätzliche Sperrdialoge, wenn der
  Launcher freigegeben ist.
- **Windows:** Ubisoft-Spiele werden erkannt; Launcher-Einträge zählen nicht als Spiel.
- **Windows:** Minecraft: Gaming Services und GameInput gehören zur Basis, die Java Edition zählt als Spiel.

## 0.45.0 – 2026-11-21

### Features

- **Server:** Neu ausgestellte Rechnungen tragen Logo und Namen des Dienstes aus dem Erscheinungsbild.
- **Server:** Python-Pakete und Basis-Image werden nur noch mit Hash-Prüfung installiert.

### Fixes

- **Linux:** Verbindung zu `https://`-Servern mit neueren `python-websockets` (ab 14) repariert.
- **Linux:** Nicht reagierende Verbindungen der Tray-App werden sofort getrennt.
- **Server:** `docker-compose.yml` leitet `http://` dauerhaft auf `https://` um.

## 0.44.2 – 2026-11-21

### Fixes

- **Server:** Weitere Schutz-Header in jeder Antwort, u. a. `Permissions-Policy`.

## 0.44.1 – 2026-11-20

### Fixes

- **Sicherheit:** **Linux/Windows:** Eine lokale Tray-Verbindung konnte die Durchsetzung anhalten
  ([GHSA-8rhw-3w88-c4q5](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-8rhw-3w88-c4q5)).
- **Sicherheit:** **Linux/Windows:** Fehlende Mengenbegrenzung für Nachrichten des Kindes
  ([GHSA-9jpp-3jrg-6832](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9jpp-3jrg-6832)).
- **Sicherheit:** **Linux/Windows:** Server-Umzug auf eine unverschlüsselte Adresse
  ([GHSA-pc77-rv46-jjjp](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-pc77-rv46-jjjp)).
- **Sicherheit:** **Server:** Versuchsgrenze für den Authenticator-Code bei gleichzeitigen Anfragen
  ([GHSA-9j39-9rgp-64qj](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9j39-9rgp-64qj)).
- **Sicherheit:** **Server:** Kopplungscode bei gleichzeitiger Nutzung mehrfach einlösbar
  ([GHSA-cxr8-m76j-x35w](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-cxr8-m76j-x35w)).
- **Sicherheit:** **Server:** Absenderadresse aus nicht vertrauenswürdigen Proxy-Headern; neue Einstellung
  `TRUSTED_PROXIES` ([GHSA-j2pc-62p2-gg7j](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-j2pc-62p2-gg7j)).
- **Sicherheit:** **Server:** Zahlungs-Webhook wertete Daten vor der Authentifizierung aus
  ([GHSA-5cv2-m8xm-h356](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-5cv2-m8xm-h356)).
- **Sicherheit:** **Server:** Ressourcenverbrauch beim Familien-Import
  ([GHSA-mj6x-2wj9-rfx2](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-mj6x-2wj9-rfx2)).
- **Sicherheit:** **Server:** Gleichzeitige Aktionen auf dieselbe Rechnung
  ([GHSA-p67g-62fj-w22c](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-p67g-62fj-w22c)).
- **Linux/Windows:** Beschädigte Zustandsdateien verhindern den Start des Agenten nicht mehr.
- **Server:** Nachrichten der Agenten werden im Hintergrund verarbeitet, die Nutzung mit einer Abfrage verbucht.
- **Server:** Versionierte statische Dateien werden lange im Browser zwischengespeichert.

## 0.44.0 – 2026-11-20

### Features

- **Server:** Strengere Content Security Policy: keine eingeschleusten Styles mehr (ohne `unsafe-inline`).

### Fixes

- **Server:** Die Restzeit in der Übersicht bricht nicht mehr um; „Zuletzt gesperrt“ ist auf dem Handy vollständig.
- **Server:** Das Diagramm „Bildschirmzeit je Tag“ passt auf schmale Bildschirme.
- **Server:** Keine unverständliche Browser-Meldung, wenn der Passkey-Vorschlag nicht verfügbar ist.
- **Server:** Einheitliche Abstände bei Knöpfen und Auswahlfeldern.

## 0.43.0 – 2026-11-20

### Features

- **Server:** Anmeldung mit Passkey für Eltern und Betreiber; Hinweis-Mail bei jedem neuen oder gelöschten Passkey.

## 0.42.0 – 2026-11-20

Die Versionen 0.39.0 bis 0.41.0 wurden nicht einzeln getaggt; ihre Änderungen sind hier enthalten.

### Features

- **Tray:** Unter Linux ein Tray-Symbol wie unter Windows: KidCTL-Symbol mit farbigem Statuspunkt, passend zu
  heller oder dunkler Leiste.
- **Server:** Der Verwaltungsbereich nutzt die Navigation der Eltern-Oberfläche.
- **Server:** Einladungscodes lassen sich per Mail verschicken und erneut senden.
- **Server:** Link zur Homepage des Betreibers unter der Anmeldung.
- **Server:** Anmeldung in zwei Schritten: erst Passwort, dann Code aus der Authenticator-App.

## 0.38.0 – 2026-11-19

### Features

- **Tray:** Unter Windows im Stil von Windows 11: heller oder dunkler Modus, Akzentfarbe, Tray-Symbol mit
  Statuspunkt, Benachrichtigungen mit Logo.
- **Windows:** Aufgeräumter Installer, Server-Adresse und Kopplungscode stehen untereinander.

## 0.37.0 – 2026-11-19

### Features

- **Server:** Einheitliche HTML-Mails mit Logo, hellem und dunklem Modus, Textfassung und Fußzeile mit Grund und
  Anbieter-Angaben.
- **Server:** Verwaltung: Vorschau und Testversand jedes Mailtyps; Newsletter in Markdown mit Vorschau.

## 0.36.0 – 2026-11-19

### Features

- **Windows:** Spiele aus EA app, GOG Galaxy und Battle.net werden erkannt; von Launchern gestartete Spiele zählen
  auch ohne vorherige Erkennung.

### Fixes

- **Windows:** Neu über Steam installierte Spiele zählen nach wenigen Sekunden statt nach Stunden als Spiel.

## 0.35.0 – 2026-11-18

### Features

- **Server:** Eigenes Erscheinungsbild (Whitelabel): Name, Logo und App-Icon, mit „powered by KidCTL“.
- **Server:** Newsletter mit Zustimmung je Familie (gehosteter Betrieb).
- **Server:** Verwaltung: Familiensuche mit erweiterten Filtern; eigenes Profil für Betreiber mit Passwort,
  Authenticator und Sitzungen.

### Fixes

- **Server:** Die untere Leiste der PWA zeigt den Eintrag „Support“ vollständig.
- **Server:** Verwaltung: Abstände und Ausrichtung in Familien- und Rechnungsansicht korrigiert.

## 0.34.1 – 2026-11-18

### Fixes

- **Sicherheit:** **Server:** Der Sprachumschalter konnte auf fremde Websites weiterleiten (betroffen 0.26.0–0.34.0;
  [News](https://kidctl.de/de/news/2026-11-18-version-0-34-1/)).

## 0.34.0 – 2026-11-18

### Features

- **Server:** Weitere Eltern per Einladungslink statt eines Accounts mit vorgegebenem Passwort.
- **Server:** Familienname; Export aller Daten einer Familie als ZIP und Import in eine leere Familie.
- **Server:** Verwaltungsbereich `/admin` für Betreiber mehrerer Familien: Rollen, Protokoll, Übersicht mit Suche
  und Filtern, Detailansicht.
- **Server:** Registrierung neuer Familien (`REGISTRATION=open|invite|closed`) mit Einladungscodes, Testphase und
  Abo-Vorbereitung.
- **Server:** Support-Freigabe (nur lesend, befristet, protokolliert) und Support-Tickets.
- **Server:** Rechnungen mit Storno und Archiv.

### Fixes

- **Server:** Aktualisierte Abhängigkeiten (Dependabot).

## 0.33.0 – 2026-11-17

### Features

- **Server:** PostgreSQL mit Migrationen; einmalige Übernahme aus SQLite (`cli import-sqlite`), Backup per
  `pg_dump`.
- **Server:** Betriebsart `KIDCTL_MODE=single|saas` mit Familien; Anmeldung per E-Mail mit Bestätigung.
- **Server:** Namen, Chat, Protokoll, Statistik und E-Mail-Adressen sind mit einem Schlüssel je Familie
  verschlüsselt (`KIDCTL_MASTER_KEY`).
- **Server:** Familie löschen per Schlüssel, Aufbewahrungsfristen, Chat leeren.
- **Server:** WebUI und Bericht-Mail im Material-3-Stil, für das Handy gebaut, hell und dunkel.
- **Server:** `/.well-known/security.txt`.
- **Tray:** Beim ersten Anmelden zeigt die Tray-App einmalig, was kidCTL erfasst und was nicht.
- **Linux/Windows:** Ruhemodus („KidCTL pausiert“) und automatischer Wechsel bei einem Server-Umzug.

### Fixes

- **Server:** Der Tooltip der Tagesbalken in der Statistik wird nicht mehr abgeschnitten.

## 0.32.7 – 2026-11-10

Enthält auch die nicht getaggten Versionen 0.32.1 bis 0.32.6.

### Features

- **Server:** Die Seite eines Kindes ist in Reiter aufgeteilt: Heute, Zeiten, Internet, Programme, Statistik,
  Protokoll, Chat.
- **Server:** Die Kopplungsseite zeigt die Wege für Windows und Linux.
- **Server:** Lizenz AGPL-3.0-or-later; Link „Quellcode“ in der Fußzeile (`SOURCE_URL`).
- **Server:** `/repo/` listet die Windows-Installer zum Herunterladen.
- **Server:** Steam ist ein gemeinsames Programm für Linux und Windows.

### Fixes

- **Windows:** Der Agent stürzt im abgesicherten Modus nicht mehr ab.
- **Server:** Befunde einer Sicherheitsprüfung des Gesamtsystems behoben.
- **Windows:** Kopplung auf frischen Rechnern scheiterte an fehlenden Stammzertifikaten.
- **Windows:** Die App „Einstellungen“ gehört zur Basis und wird nicht mehr beendet.
- **Windows:** Das Ausführverbot im Benutzerprofil gilt nur im Modus „Sperren“.

## 0.1–0.32: erste Entwicklung

Oktober bis Anfang November 2026, ohne Tags.

- **Server:** Eigener Server mit Eltern-WebUI als PWA, Authenticator-Pflicht, Push-Benachrichtigungen und
  Nutzungsbericht per Mail.
- **Linux:** Agent für Arch Linux mit KDE Plasma (Wayland): Tageskontingent und Zeitfenster je Wochentag,
  Vorwarnung, Abmeldung und Login-Sperre, auch offline.
- **Linux:** Programm-Whitelist, Website-Filter per DNS mit fertigen Bündeln, Updates aus einem signierten
  Pacman-Repository.
- **Tray:** Restzeit, Chat mit den Eltern, Anfragen nach mehr Zeit und nach Freigaben.
- **Server:** Spiele-Limit je Wochentag und Spielzeit je Spiel in der Statistik.
- **Linux:** GNOME, Debian 13 und Ubuntu 24.04/26.04 mit signiertem APT-Repository.
- **Server:** Deutsch und Englisch für WebUI, Mails, Push und alles, was das Kind sieht.
- **Windows:** Windows 10 und 11 mit Bildschirmzeit, Programmkontrolle, Website-Filter, Spiele-Limit und Tray-App;
  Installer vom eigenen Server, Selbst-Update mit Signaturprüfung.
