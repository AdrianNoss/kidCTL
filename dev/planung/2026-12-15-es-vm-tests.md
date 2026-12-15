# Spanisch auf echten Kinderrechnern (VM-Test, 2026-12-15)

Stand: `dev` @ `df258b4` (Ticket #28, PR #29, Nacharbeit `0bf9340`). Server: `dev/devserver.sh` auf dem Host
(PostgreSQL `kidctl-pg`). Bilder: [`2026-12-15-es-vm-tests/`](2026-12-15-es-vm-tests/).

## Ergebnis

| Bereich | Linux (Arch, Plasma 6.8 Wayland) | Windows 11 Pro |
|---|---|---|
| Tray-Menü und Fenster (Chat, Verlängerung, Gesperrt, Aufgabe, Info) | spanisch | spanisch nur mit Sprachpaket (s. u.); `winshots.py --lang es` ok |
| Hinweis Chat, Genehmigung, Datenträger | spanisch | **Fund 1**, behoben |
| Restzeit-Warnung, Zeitende, Sperre mit Vorwarnung | spanisch, **Fund 2 + 3**, behoben | spanisch nach Fix 1/2 |
| Anfragen (Verlängerung, Aufgabe erledigt) | spanisch | Dialoge per winshots geprüft |
| Login-Sperre | Systemsprache (`/etc/locale.conf`): es_ES/es_MX spanisch, de/en unverändert | Konto wird ausgeblendet, kein Text |
| Datum/Dauer | `Tú · 15/12 17:03`, `1 h 59 min`, `lun 07/12` | `15/12 17:49` (winshots) |
| Eltern: Push | spanisch; Gegenprobe de/en unverändert | – |
| Eltern: Mail | Bestätigungsmail und Wochenbericht spanisch, **Fund 4** behoben; Bericht de/en unverändert | – |
| Gegenprobe Kind de/en | Tray und Warnung unverändert (de: „Verlängerung anfordern“, en jetzt „Request more time“) | Toast de/en korrekt |

## Funde

1. **Windows-Agent lud seine Kataloge nie** (`agent/kidctl_agent/win/langs.py`). `i18n.install()` stand nur in
   `kidctl_agent/lang.py`, das nur der Linux-Agent importiert. Folge: alle Agent-Hinweise unter Windows (Restzeit,
   Sperre, Chat, Genehmigung, Login-Sperre-Meldung) waren immer deutsch – auch für Englisch, also schon vor Spanisch.
   Beleg: in der VM `import kidctl_agent.win.agent` → `i18n._catalogs == {}`; Toast „Nachricht von mama“ bei
   `PreferredUILanguages = es-ES` (Bild `windows-chat-vorher-nachher.png`). Fix: `i18n.install()` in `win/langs.py`.
   Test: `test_windows_agent_loads_catalogs` (Subprozess, ohne Linux-Import).
2. **Knopf „Verlängerung anfordern“ fest deutsch** (Linux `usersession.notify`, Windows `win/desktop.notify`,
   Vertrauensmodus `ScreenTexts.action`). Beleg (dbus-monitor, Sitzung es): Text spanisch, Knopf
   „Verlängerung anfordern“. Betraf auch Englisch. Fix: Standardbeschriftung `_("Verlängerung anfordern")` in der
   Sprache der Meldung; neue Einträge in `agent/kidctl_agent/locale/{en,es}.po`. Test:
   `test_request_button_in_child_language` (de/en/es, beide Plattformen).
3. **„Quedan 1 minuto“** (falscher Numerus): `Noch {time}` ist ohne Pluralform übersetzt. Fix: „Tiempo restante:
   {time} …“ bzw. „Tiempo de juego restante: …“, „Tiempo restante para {name}: …“ (wie die Tray-Zeile). Test:
   `test_spanish_remaining_time_without_verb_agreement`.
4. **Wochenbericht „vs. Semana anterior“** (Großschreibung mitten im Satz). Fix: `semana anterior`/`mes anterior` in
   `server/app/locale/es.po`. Test: `test_compare_label_lowercase_mid_sentence`.

Nicht behoben (kein Spanisch-Fehler, gleich in de/en): Chat-Blase „Spielzeit: +20 min Spielzeit“ doppelt.

## Nicht bzw. eingeschränkt testbar

- **Windows-Anzeigesprache Spanisch braucht ein Sprachpaket.** Installiert sind nur de-DE und en-US. Ohne Paket
  liefert `GetUserDefaultUILanguage` weiter 0x0407 – die Tray-App bleibt deutsch, der Agent (liest
  `PreferredUILanguages` aus der Registry) spricht spanisch. Kein Download gemacht; geprüft per Registry
  (`es-ES`, `es-MX`, `en-US`, `de-DE`) und `dev/winshots.py --lang es,de,en`. Mit `Install-Language es-ES` (Download)
  wäre der Durchgang vollständig.
- Windows-Meldung „Anmeldung gesperrt“ (gesperrtes Kind meldet sich trotzdem an): nicht auslösbar, das Konto ist bei
  Sperre ausgeblendet. Text kommt aus demselben Katalog (Fund 1).
- Linux-Login-Sperre in einer anderen Sprache als die Systemsprache: so gebaut (vor der Anmeldung gibt es keine
  Sitzungssprache), unverändert.
- Newsletter und Release Notes: bekannte Ausnahme (Englisch), nicht geprüft.
- Ausgelieferte Web-Push-Dienste: lokal mit eigenem Empfänger (Abo mit `http://127.0.0.1:8765`, Nachricht mit
  `http_ece` entschlüsselt); Mails an eine lokale SMTP-Senke.

## Befehle (Auszug)

```bash
dev/vm/vm.sh snapshot vor-es-test --apply; dev/vm/vm.sh start --no-gl   # QMP-Screenshots gehen nur ohne virgl
dev/vm/vm.sh ssh 'cd /opt/kidctl-src/packaging/arch && SRCDEST=/var/tmp/kb BUILDDIR=/var/tmp/kb PKGDEST=/var/tmp/kb makepkg -f; sudo pacman -U /var/tmp/kb/*.zst'
# Locale: de_DE, es_ES, es_MX in /etc/locale.gen, locale-gen; kind: ~/.config/plasma-localerc LANG=es_ES.UTF-8, LANGUAGE=es
dev/vm/vmctl.py ~/.local/share/kidctl-vm/qmp.sock type kind   # Anmeldung, Klicks, shot
dev/webctl.py chat 4 "…" | lock 4 30 1 | schedule 4 10 08:00 23:59 10 | unlock 4
sudo -u kind DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1001/bus dbus-monitor "interface=org.freedesktop.Notifications,member=Notify"
echo LANG=es_MX.UTF-8 | sudo tee /etc/locale.conf; sudo systemctl restart kidctl-agent; cat /run/kidctl/locked-message
# Windows: Installer KidCTL-Setup-0.54.0dev442.exe (Lauf 49345092554, „Vorab-Pakete (dev)“), Fixes per winsync.sh
Set-ItemProperty "Registry::HKEY_USERS\<SID kind>\Control Panel\Desktop" PreferredUILanguages -Type MultiString es-ES
dev/winshots.py --lang es,de,en --scheme light
```

Tests: `pytest` Agent 413 grün (1 übersprungen), Server `tests/test_report.py` 7 grün, `ruff check` ohne Befund.

Aufgeräumt: Plasma-Sprache von `kind` und `/etc/locale.conf` zurück, Zeitplan von Kind 4 und 1 wieder wie vorher,
Eltern-Konto `mama` ohne Mailadresse und Sprache wie vorher, Test-Push-Abo gelöscht, Windows `PreferredUILanguages`
wieder `de-DE`. In der Linux-VM bleiben die Locales es_ES/es_MX erzeugt und das Paket 0.53.0 aus dev installiert,
in der Windows-VM 0.54.0dev442 plus Arbeitsstand (Snapshots `vor-es-test` in beiden VMs).
