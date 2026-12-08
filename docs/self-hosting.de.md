# Kindersicherung selbst hosten (Docker)

Kindersicherung selbst hosten statt in der Cloud: Der KidCTL-Server läuft per Docker Compose auf eurem eigenen Server,
alle Daten der Familie bleiben dort.

## Warum selbst hosten

- **Eure Daten bleiben bei euch:** Regeln, Nutzungsstatistik und Chat liegen in eurer eigenen Datenbank, nicht bei
  einem Anbieter. Namen, Chat, Protokoll, Statistik und E-Mail-Adressen sind je Familie verschlüsselt.
- **Kein Konto bei Dritten:** Eltern melden sich mit Passwort und Authenticator-App oder mit Passkey an.
- **Freie Software:** KidCTL steht unter der AGPL-3.0; Self-Hosting ist vollständig und kostenlos.
- **Keine Werbung, kein Tracking.** Die tägliche Abfrage nach einer neuen Version sendet keine Daten über die Familie
  und lässt sich abschalten ([Updates](updates.de.md#version-und-neuigkeiten)).

## Was ihr braucht

- einen Linux-Server mit Docker und Docker Compose, erreichbar über eine eigene Subdomain mit HTTPS (die
  mitgelieferte Konfiguration erwartet Traefik als Reverse Proxy)
- ein Smartphone mit Authenticator-App für die Anmeldung der Eltern
- optional einen SMTP-Zugang für Mails (Passwort vergessen, Nutzungsbericht)

## Aufbau

| Teil | Aufgabe |
|---|---|
| Server (Container `kidctl`) | Weboberfläche für Eltern (auch als App aufs Handy), Schnittstelle für die Kinderrechner |
| Datenbank (Container `kidctl-db`) | PostgreSQL, nur für den Server erreichbar |
| Ordner `./data` | Datenbank, tägliche Backups, Sperrlisten, Paket-Repository |
| Kinderrechner | Agent unter Windows oder Linux, verbindet sich mit eurem Server |

## Einrichten in Kürze

1. Code holen, `.env` mit eigenen Schlüsseln anlegen und den Server per `docker compose up -d --build` starten:
   [Server](server.de.md).
2. Ersten Eltern-Account anlegen und die Kinderrechner koppeln: [Installation](installation.de.md).
3. Den Ordner `./data` extern sichern: [Backup und Wiederherstellung](backup.de.md).
4. Updates holen: [Updates](updates.de.md).

## Gut zu wissen

- Den Server betreibt ihr selbst – Updates, Backup und Erreichbarkeit liegen bei euch.
- Die Kinderrechner arbeiten auch offline mit den zuletzt bekannten Regeln weiter.
- Wer keinen eigenen Server betreiben möchte: Eine gehostete Variante ist geplant (Roadmap, nach 1.0).
