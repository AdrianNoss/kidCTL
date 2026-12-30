# Grenzen und bekannte Lücken

KidCTL macht es Kindern schwer, Regeln zu umgehen – vollständige Sicherheit gibt es aber nicht. Diese Seite nennt
offen, was KidCTL bewusst nicht kann und wo bekannte Lücken sind. Sie ist die vollständige Liste; die Kurzfassung
steht im README.

> [!NOTE]
> Was hier steht, gilt nicht als Sicherheitslücke im Sinne der [Sicherheitsrichtlinie](../SECURITY.de.md). Neue
> Wege, wie ein Kind ohne Admin-Rechte Zeitlimit, Programm- oder Website-Filter umgeht, bitte vertraulich melden.

## Überall

- **Physischer Zugriff:** Ohne [Härtung](hardening.de.md) lässt sich jede Sperre umgehen, z. B. mit einem
  USB-Stick oder über das Bootmenü. KidCTL selbst schützt nur das laufende System.
- **Keine Leerlauferkennung:** Die Bildschirmzeit läuft weiter, solange das Kind angemeldet ist – auch wenn es
  gerade nichts tut.
- **„Zählt nicht“ nach geöffneten Programmen:** KidCTL sieht, welche Programme laufen, nicht welches Fenster vorne
  ist. Programme außerhalb der Programmliste (z. B. portabel heruntergeladen) erkennt es nicht als „anderes
  Programm“ – außer Browsern. Ohne Programmkontrolle „Sperren“ kann ein Kind so ein solches Programm neben einer
  Lern-App nutzen, ohne dass Zeit läuft. Was eine ausgenommene App selbst anzeigt (z. B. eingebettete Webinhalte),
  prüft KidCTL nicht.
- **Familienpause mit erlaubten Programmen:** Alles andere schließt KidCTL erst nach dem Start; ein Programm kann kurz
  aufblitzen. Was ein erlaubtes Programm selbst anzeigt (z. B. eingebettete Webinhalte), prüft KidCTL nicht. Ohne
  Programmkontrolle „Sperren“ fehlt in der Pause deren zusätzlicher Schutz (Ausführverbot im Benutzerordner). Wer ganz
  sichergehen will, pausiert ohne erlaubte Programme.
- **Limits für Programme nach Name und Kategorie:** Ein Programm-Limit erkennt das Programm an seiner Datei bzw. an
  seiner Kategorie in der Programmliste, Browser zusätzlich am Programmnamen. Ein umbenannter portabler Browser oder
  ein Programm ohne passende Kategorie (unter Windows wird sie am Namen geschätzt) fällt nicht unter die Kategorie;
  dagegen hilft die Programmkontrolle „Sperren“. Webseiten im Browser (z. B. Web-Chat) zählen nur zum Limit
  *Browser*, nicht zu *Chat*.
- **KI-Kategorie:** Das Limit *KI* gilt nur für bekannte KI-Programme, erkannt an festen Kennungen. Umbenannte und
  unbekannte Programme, GPT4All unter Windows und KI-Werkzeuge im Terminal fallen nicht darunter. Auf KI-Websites misst
  KidCTL keine Zeit; sie lassen sich nur sperren oder freigeben.
- **KI-Chatbots sperren:** Gesperrt werden die Adressen bekannter Dienste, neue oder kleine Anbieter nicht. Erreichbar
  bleiben KI-Antworten in Google, Bing und DuckDuckGo, KI-Funktionen in Browser und Windows, KI in anderen Apps (z. B.
  Snapchat oder WhatsApp) und Microsoft 365 Copilot (`m365.cloud.microsoft`), weil sie unter denselben Adressen laufen
  wie der übrige Dienst. Die Copilot-Website verweist für den Chat teilweise dorthin – wer Copilot ganz sperren will,
  trägt `m365.cloud.microsoft` zusätzlich bei den gesperrten Domains ein (sperrt auch die Startseite von Microsoft 365).
- **USB-Sticks und externe Datenträger:** Ohne die Einstellung „USB-Datenträger sperren“ schränkt KidCTL das
  Einbinden nicht ein. Programme darauf sperrt dann nur die Programmkontrolle „Sperren“, und zwar erst nach dem Start
  (unter Windows prüft sie alle 0,5 Sekunden). Bibliotheken, die ein freigegebenes Programm vom Datenträger lädt,
  sperrt sie nicht. Freigeben lassen sich Programme auf Wechseldatenträgern nicht, weil das Kind den Inhalt
  austauschen kann. Spiele aus einem freigegebenen Launcher (z. B. eine Steam-Bibliothek auf einer erlaubten
  USB-Platte) und Store-Apps auf externen Laufwerken laufen weiter. Unter Windows gelten Thunderbolt-Platten (NVMe)
  nicht als Wechseldatenträger.
- **USB-Sperre ist eine Hürde, keine Sicherheit:** Erlaubte Datenträger erkennt KidCTL an der Seriennummer; manche
  Sticks lassen sich mit Herstellerwerkzeugen umprogrammieren, billige Sticks teilen sich oft eine Seriennummer (die
  sind dann nicht erlaubbar). Netzwerkfreigaben, Cloud-Ordner und Downloads deckt die Sperre nicht ab – dagegen hilft
  nur die Programmkontrolle „Sperren“. Neu eingesteckte Datenträger erkennt der Agent im 5-Sekunden-Takt.
- **VPN und feste IP-Adressen:** Der Website-Filter arbeitet über DNS (Namensauflösung). Wer eine Website direkt
  über ihre IP-Adresse aufruft (auch DNS-over-HTTPS über eine IP-Adresse) oder ein VPN mit fest eingetragenen
  IP-Adressen nutzt, umgeht ihn. VPNs werden nicht aktiv erkannt.
- **Steam:** Wer Steam freigibt, gibt faktisch alles frei, was über Steam gestartet werden kann – auch über
  „Nicht-Steam-Spiel hinzufügen“. Die Steam-Bibliothek gehört dem Kind (Steam aktualisiert sich selbst), Steam ist
  nur als Ganzes steuerbar. Bei Steam und Heroic gibt es keine Steuerung einzelner Spiele.
- **Blacklist-Ausnahmen:** Eine Ausnahme gilt nicht für genauere Einträge einer Sperrliste (Beispiel: Ausnahme
  `example.com`, die Liste sperrt `ads.example.com` – das bleibt gesperrt).
- **Chat:** keine Bilder oder Dateien, keine Lesebestätigungen.
- **Familie gelöscht, Gerät entfernt:** Ein Agent, der in diesem Moment nicht verbunden ist, erfährt davon nichts und
  wendet weiter die zuletzt gespeicherten Regeln an, bis er deinstalliert wird. Verbundene Agenten heben beim Löschen
  der Familie alle Einschränkungen auf.
- **Ferien und Feiertage offline:** Der Rechner kennt die Regeln der nächsten 7 Tage (Ferien und Feiertage
  eingerechnet). Ist er länger als 6 Tage ohne Verbindung zum Server, wiederholt sich diese Woche – Ferienbeginn
  oder -ende und Feiertage danach greifen erst, wenn er wieder verbunden ist.
- **Zeitkonto und Offline-Nutzung:** Das Guthaben rechnet der Server aus der gemeldeten Nutzung. Ein Rechner ohne
  Verbindung bekommt kein neues Guthaben. Meldet ein Rechner die Nutzung vergangener Tage erst Tage später, kann in
  der Zwischenzeit zu viel Guthaben gegolten haben; danach wird neu gerechnet.
- **Kein Browserverlauf:** KidCTL speichert bewusst nicht, welche erlaubten Websites besucht wurden – nur, was
  gesperrt wurde.
- **Server im gemeinsamen Docker-Netz:** Für Login-Sperren und `ADMIN_ALLOW_NETS` zählt die von Traefik gemeldete
  Adresse, sofern die Verbindung aus `TRUSTED_PROXIES` kommt (Standard: private Netze). Andere Container im selben
  Netz können sich dann als beliebige Adresse ausgeben; dagegen hilft nur, `TRUSTED_PROXIES` auf die Adresse des
  Traefik-Containers zu setzen (siehe [Server](server.de.md)).
- **Nintendo Switch:** KidCTL sieht die Spielzeit nur so oft, wie die Switch sie an Nintendo meldet, und fragt
  einmal pro Minute ab. Limit- und Sperränderungen übernimmt eine Switch ohne Internet erst, wenn sie wieder online
  ist; bis dahin gilt ihr letztes Limit. Gleichzeitige Nutzung von Computer und Switch zählt doppelt. Auf einer
  Konsole mit Profilen mehrerer Kinder steuert KidCTL das Limit nicht; dort zählt die Switch-Zeit nur am Computer
  (siehe [Nintendo Switch](nintendo.de.md)).
- **Server übernommen:** Wer den Server vollständig kontrolliert, kann die Daten der Familien lesen, Regeln ändern oder
  aufheben, Kinder sperren und ihnen Nachrichten senden. Befehle vorgeben oder Programme ohne unsere Signatur
  installieren soll er auf den Kinderrechnern nicht können. Er kann die Computer aber über die Umzugsfunktion dauerhaft
  auf einen anderen Server umleiten; das bleibt bestehen, auch wenn der eigene Server wieder sauber ist. Nach einem
  solchen Vorfall deshalb alle Computer der Kinder neu koppeln.

## Linux

- **Desktops:** nur KDE Plasma und GNOME unter Wayland; kein X11, keine anderen Desktops (Cinnamon und COSMIC
  sollen folgen).
- **Debian/Ubuntu, Fedora, openSUSE:** nur 64-Bit-PCs (amd64).
- **USB-Sperre und Handys:** Handys und Kameras sperrt KidCTL, indem es dem Kind den Zugriff auf das Gerät entzieht.
  Bis dahin können einige Sekunden vergehen; ein Dateimanager, der das Handy in dieser Zeit geöffnet hat, wird beendet.
  Sticks, die vor dem Einschalten der Sperre eingehängt waren, hängt KidCTL aus (sind sie gerade belegt: nur noch
  lesbar).
- **GNOME-Sperrbildschirm (GNOME 50, z. B. Fedora 44):** GNOME entsperrt den Bildschirm, obwohl die Login-Sperre die
  Anmeldung ablehnt. Das Kind kommt so nur in die laufende Sitzung zurück, bis KidCTL sie nach der Vorwarnung
  beendet; eine neue Anmeldung bleibt gesperrt.
- **Fedora KDE (Plasma Login Manager):** Die Login-Sperre greift, der Anmeldebildschirm zeigt aber nur „Anmeldung
  fehlgeschlagen“ ohne Hinweis auf KidCTL.
- **openSUSE mit GNOME:** Die AppIndicator-Erweiterung fehlt in den Standard-Repositories, daher gibt es kein
  Tray-Symbol; Restzeit und Chat über „KidCTL“ in der Anwendungsübersicht.
- **GNOME:** keine automatische Anmeldung (GDM-Autologin) für Kinder – bei aktiver Login-Sperre bliebe der
  Bildschirm schwarz. Das WebUI meldet eine solche Einstellung unter „Integrität“.
- **Ubuntu:** „Dateien“ (Nautilus) ist immer erlaubt, weil Ubuntus Desktop-Symbole es brauchen.
- **Snap und Flatpak:** Wer eine Snap- oder Flatpak-App freigibt, gibt alles in deren Sandbox frei (auch
  `snap run --shell` bzw. `flatpak run --command`). Flatpak-Apps, die das Kind nur für sich installiert
  (`flatpak --user`), werden nicht unterstützt.
- **Updates:** Der Agent aktualisiert sich unter Linux nicht selbst, sondern mit den normalen Systemupdates
  (Pacman, apt, dnf bzw. zypper).
- **Widgets und Erweiterungen:** Plasma-Widgets und GNOME-Erweiterungen, die das Kind selbst installiert, laufen
  in der Desktop-Oberfläche und sind keine Programmstarts. Zeitlimit, Website-Filter und Abmeldung umgehen sie
  nicht.
- **Shell-Befehle:** Befehle wie `sh -c …` (z. B. über KRunner) sind erlaubt, weil Teile des Systems sie brauchen.
  Starten lassen sich damit aber nur erlaubte Programme: Eigene Programme des Kindes und Skripte aus seinem
  Home-Verzeichnis laufen nicht.
- **System-Skripte:** Shell-Skripte aus `/usr`, `/etc` und `/opt` sind immer erlaubt (geprüft wird das Programm,
  das sie starten). Anwendungen, die nur aus einem Shell-Skript unter `/usr` bestehen, lassen sich daher nicht
  sperren.
- **Hilfsprogramme:** Programme, die eine freigegebene App intern aufruft (z. B. `git` aus Kate), sind gesperrt,
  bis sie selbst freigegeben werden.
- **Website-Filter:** Programme, die die Namensauflösung von systemd direkt fragen (z. B. `resolvectl`), umgehen
  ihn; Browser und normale Programme nicht. Wird die Firewall-Konfiguration neu geladen oder entfernt, kann der
  Filter bis zu 60 Sekunden offen sein, bis KidCTL ihn wiederherstellt.
- **Tooltip unter GNOME:** Die AppIndicator-Erweiterung zeigt beim Darüberfahren keinen Tooltip. Die Restzeit
  steht oben im Menü des Symbols; Warnungen und Countdown kommen wie gewohnt.
- **Lutris und Bottles:** KidCTL erkennt Windows-Spiele (Wine), die Lutris startet, und Programme aus der
  Programmliste einer Bottle (siehe [Spiele](games.de.md#lutris-und-bottles)). Nicht erkannt werden Linux-Spiele aus
  Lutris und Programme, die in Bottles nur per „Ausführen…“ ohne Eintrag in der Programmliste laufen – sie zählen
  nicht zur Spielzeit und nicht zum Spiele-Limit. Als Ausweg den Schalter „zählt als Spiel“ in der Programmliste
  nutzen, soweit das Spiel dort erscheint.

## Windows

- **Nur x64:** kein Windows auf ARM.
- **USB-Sperre:** Windows kann Datenträger nur für alle Geräte zugleich sperren. Steckt neben einem erlaubten
  Datenträger ein fremder, ist für das Kind auch der erlaubte gesperrt. Handys lassen sich unter Windows nicht einzeln
  erlauben. Windows wendet eine geänderte Sperre erst an, wenn ein Gerät neu ankommt. KidCTL startet steckende
  Datenträger dafür kurz neu: Offene Fenster darauf schließen sich, laufende Kopien brechen ab. USB-3-Platten, die
  Windows als SCSI-Gerät (UAS) einbindet, brauchen dafür unter Umständen erneutes Einstecken.
- **Anmeldebildschirm:** Bei der Login-Sperre deaktiviert KidCTL das Konto. Windows blendet es dann auf dem
  Anmeldebildschirm aus (über „Anderer Benutzer“ erscheint nur „Konto deaktiviert“); einen eigenen Hinweis gibt es
  nicht.
- **Website-Filter für den ganzen Rechner:** Es gilt der Filter des Kindes, das gerade vorne angemeldet ist – auch
  für Dienste, Hintergrundprogramme und im Hintergrund angemeldete Benutzer, also z. B. für ein Elternteil, das
  per „Benutzer wechseln“ angemeldet bleibt, und für dessen Firmen-VPN.
- **Windows-Dienste sind immer erlaubt:** Im Whitelist-Modus bleiben Windows Update, Defender, SmartScreen,
  Zeitabgleich, Zertifikate, Lizenzen und der Verbindungstest erreichbar. Bekanntes Hintergrundrauschen
  (Telemetrie, Widgets, Wetter, Edge-Konfiguration) bleibt gesperrt und erscheint nicht im Protokoll. Bing ist die
  Standardsuche in Edge und bleibt sichtbar, damit das Kind eine Freigabe anfragen kann.
- **Laufende Verbindungen:** Die Sperre nach einem Benutzerwechsel gilt nur für neue Verbindungen; ein laufender
  Download eines Kindes läuft weiter, bis er endet. Nach dem Hinzufügen eines Netzwerkadapters (z. B. VPN) kann
  Windows bis zu 30 Sekunden dessen DNS-Server nutzen.
- **Fremder DNS-Dienst:** Beim Start beendet KidCTL jeden laufenden `unbound.exe`, auch einen, der nicht zu KidCTL
  gehört.
- **Sehr kurze Programme:** Die Programmkontrolle prüft laufend die gestarteten Programme. Sehr kurzlebige Programme
  (z. B. `reg.exe` aus `cmd /c`) können durchrutschen; eigene Programme des Kindes laufen wegen des Ausführverbots
  trotzdem nicht. `cmd /c …` ist erlaubt, weil Windows-Komponenten es brauchen – was es startet, wird geprüft.
- **Freigegebene Apps im Profil:** In den Ordner einer freigegebenen App im Benutzerprofil kann das Kind eigene
  Bibliotheken (DLLs) legen – wie bei Steam.
- **Selbst installieren:** Mit aktiver Programmkontrolle kann das Kind nichts selbst installieren (Installer im
  Download-Ordner). Programme, die Windows schon beim Start blockiert, zeigen keine Meldung und kein „Freigabe
  anfragen“ – die Eltern geben sie im WebUI frei bzw. stellen zum Installieren kurz auf „Aus“.
- **Andere beschreibbare Ordner** (z. B. unter `C:\ProgramData`) haben kein Ausführverbot: Programme darin, die
  dem Kind gehören, sind gesperrt, Bibliotheken (DLLs) daraus nicht.
- **Ordner freigegebener Launcher:** Ist ein Launcher freigegeben, laufen auch Programme in seinen Spieleordnern und
  (Battle.net) in `C:\ProgramData\Battle.net` – auch wenn sie dem Kind gehören. Diese Ordner sind für alle Benutzer
  beschreibbar; ein Kind könnte dort eigene Programme ablegen und starten.
- **Minecraft Launcher:** Ist er freigegeben, laufen Programme namens `java.exe`/`javaw.exe` in seinen Paketdaten im
  Profil des Kindes (`AppData\Local\Packages\Microsoft.4297127D64EC6_…\LocalCache`) – auch wenn sie dem Kind gehören.
  Der Ordner ist für das Kind beschreibbar.
- **Store-Apps:** Die mitgelieferten Microsoft-Apps zeigen Namen aus einer festen Liste; andere Store-Apps den
  Namen aus dem App-Paket.
- **Vollbildspiele:** Vorwarn-Fenster erscheinen nicht über Spielen im exklusiven Vollbild; die Abmeldung erfolgt
  trotzdem.
- **Spiele ohne Launcher:** Ein Spiel, das ohne Launcher und ohne bekanntes Manifest direkt über seine `.exe`
  gestartet wird, zählt nur als Spiel, wenn es in der Programmliste als „zählt als Spiel“ markiert ist.
- **Wargaming:** Dessen Spiele erkennt KidCTL nur, solange der Launcher sie startet. Der Name
  stammt aus der `.exe`, und jede `.exe` zählt als eigenes Spiel.
- **Tray-App:** Ein Kind könnte die Anzeige der Tray-App anderer Benutzer verfälschen. Die Durchsetzung durch den
  KidCTL-Dienst ist davon nicht betroffen.
- **Ohne Code-Signatur:** SmartScreen fragt beim ersten Installieren nach, Defender kann Fehlalarme melden – siehe
  [Code-Signatur](code-signing.de.md).
- **Sprachen:** WebUI, Mails, Push und alles auf dem Kinderrechner gibt es auf Deutsch, Englisch und Spanisch.
  Projektseite, Anleitungen in `docs/` und Newsletter-Texte gibt es nur auf Deutsch und Englisch – spanische
  Nutzer sehen die englische Fassung. Gesetzliche Feiertage erscheinen auf Spanisch mit englischen Namen.
