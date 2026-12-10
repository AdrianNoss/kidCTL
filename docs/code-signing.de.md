# Code-Signatur

[English](code-signing.md) · **Deutsch**

**Stand:** Die Windows-Installer sind derzeit **nicht code-signiert** (Authenticode). Ein Antrag bei der
SignPath Foundation wurde im November 2026 abgelehnt, weil das Projekt noch nicht bekannt genug ist; ein neuer
Antrag ist für später geplant. Bis dahin fragt Windows SmartScreen beim ersten Start nach.

## Wie die Windows-Installer gebaut werden

Der Windows-Installer `KidCTL-Setup-<Version>.exe` wird aus diesem Repository vom GitHub-Actions-Workflow
[`.github/workflows/release.yml`](../.github/workflows/release.yml) auf einem von GitHub bereitgestellten Runner
gebaut (`packaging/windows/build.py ci`). Jedes [Release](https://github.com/AdrianNoss/kidCTL/releases) nennt die
SHA-256 des Installers und verlinkt den Bau-Lauf. Der Workflow ist darauf vorbereitet, den Installer zum Signieren
einzureichen, sobald ein Signaturdienst verfügbar ist; signiert würden ausschließlich Bauten aus diesem Workflow.

Der Installer enthält Fremdkomponenten unverändert und nicht von uns signiert: die Embeddable-Distribution von
Python (signiert von der Python Software Foundation), Python-Wheels von PyPI und Unbound von NLnet Labs. Alle sind
mit SHA-256 in [`packaging/windows/vendor.lock`](../packaging/windows/vendor.lock) festgeschrieben.

Linux-Pakete werden getrennt mit dem eigenen GPG-Schlüssel des Projekts signiert (Pacman-, APT- und RPM-Repository);
automatische Windows-Updates prüft der Agent zusätzlich anhand einer Ed25519-Signatur von `latest.json`.

## Wer signiert die Pakete?

Das [fertige Server-Image](server.de.md#fertiges-image-ghcr) enthält die Pakete für die Kinderrechner. Für sie gilt:

- **Adrian Noss signiert sie lokal** auf einem privaten Rechner. Die Schlüssel liegen nie bei GitHub, in CI oder auf
  einem Server.
- **Der Server ist nur der Transportweg.** Er liefert die Pakete aus, kann sie aber nicht verändern, ohne dass die
  Signatur bricht.
- **Die Kinderrechner prüfen die Signatur selbst:** Pacman, APT und dnf/zypper gegen den Repo-Schlüssel, der
  Windows-Agent gegen den Ed25519-Schlüssel im Installer. Ein verändertes Paket wird abgelehnt.
- **Wer das nicht will,** betreibt ein [eigenes Paket-Repository](package-repo.de.md) mit eigenem Schlüssel; es hat
  auf dem eigenen Server Vorrang vor den Paketen aus dem Image.

Fingerabdruck des Repo-Schlüssels (OpenPGP, Ed25519, „kidctl Paketsignatur“):

```text
049DED50D025A2E36CDE1C6A7311C0B35F823184
```

Der öffentliche Schlüssel liegt im Repository unter
[`packaging/repo/kidctl-repo.asc`](../packaging/repo/kidctl-repo.asc). Das WebUI zeigt den Fingerabdruck beim
Hinzufügen eines Geräts; er muss mit diesem übereinstimmen. Der Image-Workflow prüft vor jedem Bau alle Signaturen
gegen diesen fest hinterlegten Schlüssel und bricht sonst ab.

## Team und Rollen

| Rolle | Mitglieder |
|---|---|
| Committer und Reviewer | [Adrian Noss](https://github.com/AdrianNoss) |
| Freigabe | [Adrian Noss](https://github.com/AdrianNoss) |

Änderungen von außerhalb des Teams (Pull Requests) prüft ein Committer vor dem Zusammenführen. Releases gibt
jemand mit Freigaberolle von Hand frei. Alle Teammitglieder nutzen bei GitHub eine Mehr-Faktor-Anmeldung.

## Datenschutz

KidCTL überträgt keine Informationen an vernetzte Systeme außer an den KidCTL-Server, den die installierende
Person angibt (den eigenen, selbst betriebenen Server der Eltern). Der Agent auf dem Kinderrechner sendet
Nutzungszeiten, gesperrte Aktionen, die Liste installierter Programme, lokale Benutzernamen und Chat-Nachrichten an
diesen Server und holt von dort Regeln und Updates. Es gibt keine Telemetrie und keine Verbindung zu den
KidCTL-Entwicklern oder anderen Dritten. Einzige Ausnahme: Der Server fragt einmal täglich ohne Kennungen
`https://kidctl.de/version.json` nach der neuesten Version (abschaltbar mit `UPDATE_CHECK=0`). Die Sperrlisten des Website-Filters lädt der Server von den Anbietern, die
die Eltern ausgewählt haben.

Weil KidCTL eine Kindersicherung ist, wird es von einem Elternteil oder Administrator auf dem Rechner eines Kindes
installiert, mit Wissen des Kindes: Die Tray-App zeigt die Restzeit und die aktiven Regeln. Die Deinstallation
(Einstellungen → Apps, als Administrator) aktiviert alle von KidCTL gesperrten Konten wieder und entfernt Dienst,
Firewall-Regeln und Daten.

## Meldungen

Sicherheitsprobleme bitte vertraulich melden, wie in der [Sicherheitsrichtlinie](../SECURITY.de.md) beschrieben –
nie als öffentliches Issue.
