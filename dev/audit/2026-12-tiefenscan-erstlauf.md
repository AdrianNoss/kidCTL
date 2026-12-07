# Tiefenscan – Erstlauf (2026-12-07)

Erster Lauf der Werkzeuge aus `.github/workflows/security-deep.yml`, lokal mit denselben gepinnten Versionen und
danach im Workflow. Hier stehen nur Methode und **begründet verworfene Fehltreffer** (die stehen ohnehin als
Kommentar im Code). Echte Funde stehen ausschließlich in Code Scanning (nur mit Schreibrechten sichtbar) bzw. in
Adrians privaten Notizen – nie hier.

## Ergebnis je Werkzeug

| Werkzeug | Ergebnis |
|---|---|
| gitleaks (ganze Historie) | 5 Treffer, alle Fehltreffer → `.gitleaksignore` (Begründung je Eintrag) |
| Semgrep (nur Sicherheitsregeln) | keine Funde ab High nach Einstufung; 9 Fehltreffer per `nosemgrep` mit Grund markiert |
| Bandit | keine Funde ab High; 2 Fehltreffer per `nosec` mit Grund markiert |
| osv-scanner | keine Funde |
| Trivy (Repo, Dockerfile) | nur „Low“ (kein `HEALTHCHECK`) |
| Trivy (Server-Image) | siehe Code Scanning |
| zizmor (Workflows, `dependabot.yml`) | nach Anpassung keine Funde (Persona regular) |
| Mandantentrennung (alle Routen) | keine Funde |
| CodeQL | erst nach Abschalten des Standard-Setups (siehe `dev/repo-haertung.md`) |
| Schemathesis, ZAP | nur im Workflow, siehe Code Scanning |

## Verworfene Fehltreffer

- **SQL über `text()`** (Migrationen `0002`, `0005`, `sqlite_import.py`): Tabellen- und Spaltennamen stammen aus
  Konstanten bzw. den SQLAlchemy-Metadaten, Werte sind gebunden – keine Eingabe von außen.
- **`subprocess` mit Umgebungsvariable** (`win/usbmedia.py`, `packaging/windows/build.py`): `SystemRoot` des
  Windows-Dienstes (LocalSystem, nur mit Admin-Rechten änderbar) bzw. lokales Bauskript mit Argumenten aus dem Code.
- **Tray-Socket `0o666`** (`trayserver.py`): gewollt, jeder Benutzer darf verbinden; Berechtigung prüft der Agent
  per `SO_PEERCRED`.
- **Jinja ohne Autoescape** (`i18n_check.py`): Umgebung dient nur zum Extrahieren der Texte, es wird nichts
  gerendert.
- **ZAP „SQL Injection – SQLite/MySQL/… (Time Based)“:** Die Datenbank ist PostgreSQL; die Treffer lagen u. a. auf
  `csrf_token` und reinen Anzeige-Parametern, die keine Abfrage erreichen, und entstanden aus Zeitschwankungen im
  Runner. Der Server baut kein SQL aus Zeichenketten (nur ORM bzw. gebundene Parameter). Die Regeln für fremde
  Datenbanken filtert `to_sarif.py` (`ZAP_IGNORE`); die allgemeine Regel und die PostgreSQL-Regel bleiben aktiv.
- **Schemathesis „Statuscode/Content-Type nicht im Schema“:** HTML-Seiten und 303-Weiterleitungen sind nicht als
  API-Schema beschrieben; diese beiden Prüfungen sind abgeschaltet.
- **pip-audit `scan.txt`:** semgrep pinnt zwei Abhängigkeiten auf Stände mit bekannten CVEs; sie laufen nur im Runner
  gegen das eigene Repo. Begründete Ausnahmen im Workflow, zu entfernen, sobald semgrep nachzieht.
- **gitleaks:** `DEV_MASTER_KEY` (absichtlich öffentlicher Schlüssel nur für `KIDCTL_DEV=1`), öffentliche generische
  Windows-Installationsschlüssel der Test-VM, ein Test-Passwort, eine Versionsangabe in einer Testdatei.

## Einstufung

Semgrep CE und Bandit liefern keine `security-severity`; `.github/scan/to_sarif.py` ergänzt sie aus Schwere und
Konfidenz (hohe Schwere bei hoher/mittlerer Konfidenz → High). Ohne diese Abbildung hätte GitHub jeden Semgrep-Fund
mit Level „error“ als High gezählt – auch reine Audit-Hinweise mit niedriger Konfidenz – und die Release-Sperre
dauerhaft ausgelöst. Der Image-Scan meldet nur Pakete, für die es einen Fix gibt (`--ignore-unfixed`).

## Test der Erkennung (F4)

In einer lokalen Wegwerf-Kopie (nicht gepusht – die Fake-Secrets hätten die Push Protection ausgelöst, die nie
umgangen wird) wurden absichtliche Testfunde eingebaut und erkannt:

- `eval` auf Eingabe und `subprocess(..., shell=True)` → Semgrep (`eval-detected`, `subprocess-shell-true`) und
  Bandit (B307, B602 High).
- Fake-Secrets (AWS, Stripe) → gitleaks (3 Treffer, Werte geschwärzt) und Semgrep (`generic/secrets`).
- Workflow mit `${{ github.event.issue.title }}` in `run:` → zizmor `template-injection` (error).
- Route ohne Familienprüfung → Mandanten-Test rot (nicht eingeordnet; als Eltern-Route eingeordnet: Fremd-ID-Test
  rot).
- `guard.sh` weist `app.kidctl.de`, `dev.kidctl.de`, `kids.nossco.de` und Umgehungen (`127.0.0.1.nip.io`,
  `127.0.0.1@…`, `https://127.0.0.1`) ab (`dev/tests/test_scan_scripts.py`, Selbsttest in jedem ZAP-Lauf).
- Release-Sperre: simulierter High-Alarm → Abbruch; mit `allow_open_alerts` ohne Begründung → Abbruch; mit
  Begründung → Bau; ohne Alarme → Bau.
