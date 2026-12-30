# Nintendo Switch (experimentell)

KidCTL zeigt die Spielzeit einer Nintendo Switch beim Kind an: im Tab „Heute“ und in der Statistik. Das gilt für
die heutige Spielzeit je Profil und die gespielten Spiele, dazu Limit und Restzeit der Konsole. Die Switch-Zeit zählt
ins Kontingent des Kindes, und auf Wunsch setzt KidCTL das Tageslimit der Switch.

> [!WARNING]
> Experimentell. Nintendo bietet keine offizielle Schnittstelle. KidCTL nutzt dieselbe Cloud-Schnittstelle wie die
> App „Nintendo Switch Parental Controls“, über die Bibliothek
> [pynintendoparental](https://github.com/pantherale0/pynintendoparental). Auch Home Assistant nutzt sie. Ändert
> Nintendo etwas, kann die Anzeige ohne Vorwarnung ausfallen.

## Was KidCTL anzeigt und was nicht

- **Switch-Zeit zählt mit.** Die heutige Spielzeit aller Profile, die einem Kind zugeordnet sind, zählt in sein
  Kontingent (mit Gutschriften und Zeitkonto) und, falls gesetzt, ins Spiele-Limit. Am Computer, in der Tray-App
  („davon Nintendo Switch“) und im Tab „Heute“ ist die Restzeit entsprechend kleiner. Die Statistik der
  Bildschirmzeit zeigt weiter nur den Computer; die Switch hat eine eigene Karte. Nutzt das Kind Computer und Switch
  gleichzeitig, zählt die Zeit doppelt, weil Nintendo nur Summen liefert.
- **Limit und Restzeit gelten je Konsole.** Nintendo kennt kein Limit je Profil. Die Spielzeit und die Spiele zeigt
  KidCTL je Spielerprofil.
- **So aktuell wie die Switch.** Die Werte kommen aus der Nintendo-Cloud. Ist die Switch offline, bleibt der letzte
  Stand stehen. Im Tab „Heute“ zeigt „Neue Spielzeit zuletzt“, wann zuletzt
  neue Minuten kamen, „Abgerufen“ den letzten Abruf bei Nintendo. Die Restzeit rechnet auch die Schlafenszeit ein und
  kann deshalb sinken, ohne dass gespielt wird.
- KidCTL fragt einmal pro Minute ab. Die Statistik speichert die Spielzeit je Tag 13 Monate lang, wie die
  Bildschirmzeit (siehe [Aufbewahrung](retention.de.md)).

## Einrichten

Voraussetzung: Die Switch ist in der App „Nintendo Switch Parental Controls“ mit eurem Nintendo-Account verknüpft.

1. In KidCTL **Einstellungen → Familie → Nintendo Switch → Verbindung einrichten** wählen.
2. **Bei Nintendo anmelden** öffnen, am besten an einem Computer. Auf einem Handy mit der Nintendo-App fängt die App
   den nächsten Schritt ab.
3. Mit dem Nintendo-Account anmelden, mit dem ihr die Switch in der App verwaltet.
4. Auf der Seite „Verknüpfung mit einem externen Account“ mit der rechten Maustaste auf **„Diese Person auswählen“**
   klicken und **„Link-Adresse kopieren“** wählen. Den Button selbst nicht anklicken.
5. Den kopierten Link in KidCTL einfügen und **Verbinden** wählen. Er beginnt mit `npf54789befb391a838://auth`.

Der Anmeldelink gilt 30 Minuten und nur einmal. Klappt es nicht, unter dem Einfügefeld **Neuen Link erzeugen** wählen und von vorn beginnen.

Nach etwa einer Minute erscheinen unter *Einstellungen → Familie* die Konsolen mit ihren Spielerprofilen. Jedes Profil ordnet ihr
einem Kind zu. Profile ohne Zuordnung (z. B. eure eigenen) bleiben in der Liste, erscheinen aber bei keinem Kind. Die Konsolen stehen außerdem in der Geräteübersicht
(Profile, heutige Spielzeit, zuletzt gesehen).

## Spielzeit von KidCTL steuern

Unter *Einstellungen → Familie → Nintendo Switch* hat jede Konsole den Schalter **Spielzeit von KidCTL steuern**
(Standard: aus). Er ist nur wählbar, wenn alle zugeordneten Profile der Konsole zu genau einem Kind gehören.

- Ist er an, setzt KidCTL nach jedem Abruf auf der Switch den Timer „täglich“ und das Tageslimit auf *heute auf der
  Konsole gespielt + Rest des Kindes*. Der Rest ist der kleinere Rest aus Kontingent und Spiele-Limit, mit
  Gutschriften, Zeitkonto und Aufgaben-Zeit.
- **Gesperrt** (auch durch die Familienpause) oder **außerhalb des Zeitfensters** (auch Sperrzeiten): Rest 0, die Switch erreicht ihr Limit. Beim
  Entsperren bzw. wenn das Fenster beginnt, gibt KidCTL die Zeit wieder frei. Das dauert bis zu einem Abrufintervall.
- **Verhalten am Limit** folgt dem Modus des Kindes: normal „Software unterbrechen“, im Vertrauensmodus nur ein
  Hinweis auf der Switch.
- Mehr als 6 Stunden Limit nimmt Nintendo nicht an; ist der Rest größer, setzt KidCTL „kein Limit“.
- Geschrieben wird nur, wenn sich etwas ändert. Solange der Schalter an ist, überschreibt KidCTL Änderungen aus der
  Nintendo-App. Schlafenszeit, PIN und Inhaltsbeschränkungen fasst KidCTL nie an.
- Beim Einschalten sichert KidCTL Limit, Timer-Modus und Verhalten am Limit. Beim Ausschalten oder **Verbindung
  trennen** stellt es sie wieder her. Klappt das beim Trennen nicht (Nintendo nicht erreichbar), bleibt die
  Verbindung bestehen, bis ihr es erneut versucht.
- **Geteilte Konsolen** (Profile mehrerer Kinder) zeigen „geteilt – Limit wird nicht gesteuert“. Die Switch-Zeit
  zählt dort nur am Computer. Wird eine gesteuerte Konsole durch eine neue Zuordnung geteilt, schaltet KidCTL den
  Schalter aus und stellt die Einstellungen wieder her.
- Läuft in der Nintendo-App gerade Bonuszeit, lässt Nintendo keine Änderung zu; KidCTL zeigt das als Schreibfehler
  an der Konsole und versucht es nach der Bonuszeit wieder.

## Sicherheit und Daten

- KidCTL speichert nur die Anmeldung bei Nintendo (Session-Token), nie euer Passwort. Das Token gewährt vollen
  Zugriff auf euren Nintendo-Account. Es liegt mit dem Schlüssel eurer Familie verschlüsselt in der Datenbank. Es
  steht nicht im Export der Familie und erscheint in keinem Protokoll.
- **Verbindung trennen** löscht das Token, die Konsolen und die Zuordnungen. Die bisherige Spielzeit bleibt in der
  Statistik. Zusätzlich könnt ihr den Zugriff in eurem Nintendo-Account widerrufen.
- Nach einem Umzug auf einen anderen Server (Export/Import) die Verbindung neu einrichten.

## Wenn etwas nicht stimmt

| Anzeige | Bedeutung |
|---|---|
| „neu anmelden“ | Nintendo lehnt die Anmeldung ab (Passwort geändert, Zugriff widerrufen). KidCTL fragt nicht mehr ab, bis ihr unter *Einstellungen → Familie* neu anmeldet. |
| „Fehler“ mit Code | Nintendo war nicht erreichbar oder hat einen Fehler gemeldet. KidCTL versucht es automatisch wieder, mit wachsendem Abstand bis 15 Minuten. Angezeigt werden die letzten bekannten Werte. |
| „Fehler (update_required)“ | Nintendo erwartet eine neuere App-Version. Das behebt erst ein KidCTL-Update mit neuer Bibliothek. |
| Konsole „veraltet“ | Der letzte Abruf dieser Konsole ist fehlgeschlagen. Die Werte sind vom letzten erfolgreichen Abruf. |
| „Schreibfehler“ (Geräteübersicht) | KidCTL konnte das Limit der Switch nicht setzen, z. B. wegen Bonuszeit aus der Nintendo-App oder weil Nintendo nicht erreichbar war. Der Text steht unter *Einstellungen → Familie* an der Konsole. KidCTL versucht es beim nächsten Abruf wieder. |

## Für Self-Hoster

| Variable | Bedeutung |
|---|---|
| `KIDCTL_NINTENDO` | `1`/`0`. Standard: an im Einzelbetrieb, aus mit `KIDCTL_MODE=saas` |
| `KIDCTL_NINTENDO_INTERVAL` | Abruf je Familie in Sekunden, mindestens und standardmäßig `60` |

Der Server braucht ausgehenden HTTPS-Zugriff auf `accounts.nintendo.com`, `api.accounts.nintendo.com` und
`app.lp1.znma.srv.nintendo.net`.
