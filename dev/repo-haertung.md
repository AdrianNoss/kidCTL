# Checkliste Repo-Härtung (Adrian)

Einstellungen in GitHub, die Claude nicht setzen kann (spec.md, Teil F3). Ziel: Repo, Releases und Schlüssel lassen
sich nicht unbemerkt übernehmen. Zusammen etwa 1–1,5 h, einmalig. Stand der Dateien im Repo: `security-deep.yml`,
`release.yml` (Release-Sperre, Environment `release`), `.github/CODEOWNERS`.

**Stand 2026-12-09:** alles umgesetzt bis auf SignPath (Abschnitt 4, kommt später). Einstellungen in GitHub per API
geprüft; Konto (1) und Schlüsselsicherung (7) laut Adrian erledigt, nicht per API prüfbar.

## 1. GitHub-Konto (30 min)

- [x] Passkey oder Hardware-Schlüssel als zweiten Faktor eintragen, SMS als Faktor entfernen.
- [x] Wiederherstellungscodes neu erzeugen, ausdrucken, offline ablegen.
- [x] Settings → Developer settings → Personal access tokens: alte klassische Tokens löschen; nur fein granulierte
      Tokens mit Ablaufdatum und minimalen Rechten behalten.
- [x] Settings → Sessions / Applications: unbekannte Sitzungen und OAuth-Apps entfernen.

## 2. Ruleset für `main` (15 min)

Settings → Rules → Rulesets → bestehendes Ruleset **„leichter-schutz“** bearbeiten (Ziel: Standard-Branch):

- [x] **Bypass list leeren** (bisher: Repository-Admin „always“) – Pflicht-Checks gelten dann auch für dich.
- [x] *Restrict deletions* und *Block force pushes*: an (schon gesetzt).
- [x] *Require a pull request before merging*: an, **Required approvals 0** (du bist allein; eigene PRs kannst du
      nicht freigeben). *Require review from Code Owners* aus lassen – CODEOWNERS dient hier zur Kennzeichnung.
- [x] *Require status checks to pass*: zu „Linter und Doku“, „Server und Agent“, „Tray-App“ ergänzen:
      **„CodeQL (python)“, „CodeQL (actions)“, „CodeQL (javascript-typescript)“** (erst auswählbar, nachdem
      `security-deep.yml` einmal auf `main` gelaufen ist, also nach dem ersten PR `dev` → `main`).
- [x] *Require signed commits*: **aus** (Claude signiert nicht mit deinem Schlüssel).

Folge: `dev` → `main` nur noch per Pull Request, den du mergst (auch Sicherheitsfixes, dann sofort).

## 3. Ruleset für Release-Tags `v*` (10 min)

Settings → Rules → Rulesets → *New tag ruleset*, Ziel: Muster `v*`:

- [x] *Restrict updates* und *Restrict deletions*: an (Tags lassen sich nicht verschieben oder löschen).
- [x] *Block force pushes*: an.
- [x] *Restrict creations*: **nicht gesetzt** (Stand 2026-12-09); nur sinnvoll, wenn du Tags künftig selbst setzt (Bypass: Repository-Admin). **Achtung:** Der Job
      „version“ in `release.yml` legt das Tag bei einem Versionssprung auf `main` mit dem `GITHUB_TOKEN` an – mit
      *Restrict creations* schlägt das fehl. Entweder *Restrict creations* aus lassen oder das Tag von Hand setzen
      (`git tag v0.x.y && git push origin v0.x.y` startet den Bau ebenso).

## 4. Environments (15 min)

Settings → Environments:

- [x] **`release`** anlegen: *Required reviewers* = du; *Deployment branches and tags* = „Selected“: Branch `main`
      und Tag-Muster `v*`. Der Windows-Job in `release.yml` wartet ab jetzt bei jedem Release auf deine Freigabe
      („Review deployments“ im Actions-Lauf).
- [ ] **Später, mit SignPath:** Secret `SIGNPATH_API_TOKEN` **nur im Environment `release`** anlegen (nie als
      Repository-Secret), dazu die Repository-Variablen `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`,
      `SIGNPATH_SIGNING_POLICY_SLUG`, `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG`. Bis dahin baut der Job den Installer
      unsigniert und überspringt das Signieren.
- [x] **`security`** anlegen: **keine** Reviewer (sonst hängt der Abschluss-Job des Tiefenscans); Branches `main`
      und `dev`. Secret `SECURITY_NTFY_URL` (z. B. `https://ntfy.sh/<langes-zufälliges-topic>`), optional
      `SECURITY_NTFY_TOKEN`. Ohne Secret wird die Benachrichtigung übersprungen (der Job wird trotzdem rot).

## 5. Code Security (5 min)

Settings → Code security:

- [x] **Code scanning → CodeQL analysis: Standard-Setup ausschalten** („Disable CodeQL“ bzw. „Switch to advanced“,
      ohne die vorgeschlagene Datei anzulegen). Solange es an ist, scheitern die CodeQL-Jobs aus
      `security-deep.yml` (GitHub verarbeitet nicht beides).
- [x] Private vulnerability reporting: an lassen.
- [x] Secret scanning und Push protection: an lassen. *Non-provider patterns* ist für dieses Repo nicht verfügbar
      (Einschalten per Oberfläche und API ohne Wirkung, 2026-12-09); generische Geheimnisse deckt der Tiefenscan ab
      (gitleaks, Semgrep `generic/secrets`).
- [x] Dependabot security updates: einschalten (Dependabot-Alarme bekommen dann automatisch PRs).

## 6. Actions (5 min)

Settings → Actions → General:

- [x] *Workflow permissions*: „Read repository contents and packages permissions“.
- [x] *Allow GitHub Actions to create and approve pull requests*: aus.
- [x] *Require actions to be pinned to a full-length commit SHA*: an (alle Workflows sind schon gepinnt).
- [x] *Fork pull request workflows*: „Require approval for all external contributors“.

## 7. Signaturschlüssel (45 min, siehe Teil H, 0.5)

- [x] GPG-Repo-Schlüssel und Ed25519-Update-Schlüssel an **zwei** Offline-Orten sichern (z. B. verschlüsselter
      USB-Stick im Haus + versiegelt an zweitem Ort). Nie in GitHub, CI oder einen Passwortmanager mit Cloud-Sync
      ohne Ende-zu-Ende-Verschlüsselung.
- [x] Wiederherstellung einmal testen (Schlüssel aus der Sicherung in ein frisches `GNUPGHOME` importieren und eine
      Testdatei signieren/prüfen).

## 8. Regelbetrieb

- Montags: Code Scanning (Security → Code scanning) und Dependabot ansehen; Tiefenscan-Funde wie Meldungen nach
  `SECURITY.md` behandeln. Falsche Treffer im Alarm begründet schließen.
- Wöchentlich: `/security-review` in Claude Code (statt der KI-Action im Workflow – die läuft nur bei Pull Requests
  und schreibt Funde öffentlich in PR-Kommentare).
- Release-Sperre: `release.yml` baut nicht, solange auf `main` Alarme ab „High“ offen sind. Ausnahme nur per Start
  von Hand mit `allow_open_alerts` und Begründung (Begründung in den Changelog).
