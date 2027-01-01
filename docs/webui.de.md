# Einstellungen im WebUI

Beim Anlegen eines Kindes (*Kinder*) setzt eine **Altersvorlage** auf Wunsch passende Startwerte. Alles lässt sich danach
frei ändern; KidCTL speichert die Altersstufe nicht, und bestehende Kinder ändern sich nicht.

| Vorlage | Bildschirmzeit (Mo–Fr / Sa+So) | davon Spiele | Zeitfenster ab 8 Uhr bis | Websites | KI |
|---|---|---|---|---|---|
| 6–9 | 30 / 60 min | 20 / 40 min | 19 Uhr | nur Wikipedia, ANTON und Scratch | gesperrt |
| 10–12 | 60 / 90 min | 30 / 60 min | 20 Uhr | alle außer Werbung, Schadsoftware, Erwachseneninhalten, Glücksspiel | gesperrt |
| 13–15 | 90 / 150 min | 60 / 90 min | 21 / 22 Uhr | wie 10–12 | Websites erlaubt, Programme 30 min |
| Ab 16 | 150 / 240 min | kein Limit | 22 / 23 Uhr | wie 10–12 | erlaubt |

SafeSearch ist immer an, die Programmkontrolle immer aus. Ohne Vorlage gilt täglich 60 min von 8 bis 20 Uhr, ohne
Website-Filter und ohne Limits. Die Werte sind Vorschläge von KidCTL, keine Empfehlung einer Fachstelle.

Je Kind (Seite des Kindes):

- **Bildschirmzeit**: Wochenvorlage mit Tageskontingent und erlaubtem Zeitfenster (Werktage und
  Wochenende oder jeder Tag einzeln). Liegt „bis“ vor „Erlaubt von“ (z. B. 16:00 bis 01:00), reicht das Fenster über
  Mitternacht (Ende spätestens 06:00); die Zeit nach Mitternacht zählt schon zum Kontingent des neuen Tages.
- **Sperrzeiten**: je Tag bis zu drei Zeiten (z. B. Schule 08:00–13:00, Abendessen 18:00–19:00), in denen der Rechner
  trotz Restzeit gesperrt ist – mit Vorwarnung wie am Ende der Zeit. Optional mit Namen, den das Kind in der Tray-App
  sieht. Gutschriften heben Sperrzeiten nicht auf. Der Bereich ist eingeklappt, solange keine Sperrzeit eingetragen ist.

  > [!NOTE]
  > Sperrzeiten und Fenster über Mitternacht brauchen KidCTL ab Version 0.47 auf dem Rechner des Kindes. Ältere
  > Versionen setzen nur das Zeitfenster bis höchstens 23:59 Uhr durch; die Seite „Zeiten“ nennt solche Rechner.
- **Spiele-Limit** („davon Spiele“ in der Wochenvorlage): höchstens so viele Minuten Spiele am Tag
  (Steam, Heroic, Lutris, Bottles und Programme der Gruppe „Spiele“, nicht die Launcher; siehe [Spiele](games.de.md)). Vorwarnung 5 und 1 Minute
  vorher, danach werden Spiele geschlossen; der restliche Rechner bleibt nutzbar. Leer = kein Limit.
  Weitere Apps zählen als Spiel, wenn in der Programmliste das Kästchen „Spiel“ unter der App angehakt ist
  (z. B. Roblox oder der Minecraft-Launcher; Apps der Gruppe „Spiele“ sind immer Spiele). Nach dem Speichern stehen
  so markierte Apps – auch eigene Programme – in der Gruppe „Spiele“.

  ![Wochenvorlage mit Zeitfenstern und „davon Spiele“](img/de/game-limit.webp)

- **Limits für Programme** (Kind → *Zeiten*): eigenes Tageslimit in Minuten für ein Programm aus der Programmliste
  oder eine Kategorie – *Browser*, *Chat*, *Musik & Video* oder *KI*; höchstens 20 Limits je Kind, gleicher Wert an jedem
  Tag. Das Limit gilt innerhalb der Bildschirmzeit: Vorwarnung 5 und 1 Minute vorher, danach wird das Programm
  geschlossen und bis Tagesende bei jedem Start wieder; der restliche Rechner bleibt nutzbar. Der Tab *Heute* zeigt,
  wie viel davon heute genutzt ist, die Tray-App zeigt dem Kind die Restzeit.
  - Gezählt wird, solange mindestens ein passendes Programm geöffnet ist; mehrere gleichzeitig zählen einmal, über
    alle Rechner des Kindes zusammen. Auch „Zählt nicht“-Programme lassen sich begrenzen.
  - *Browser* erkennt KidCTL auch ohne Eintrag in der Programmliste am Programmnamen, *Chat* und *Musik & Video* an
    der Kategorie der Programme (unter Windows am Namen geschätzt).
  - *KI* umfasst bekannte KI-Programme: ChatGPT, Claude, Copilot und Perplexity sowie lokale KI wie LM Studio, Jan,
    GPT4All, Alpaca und Ollama. KI-Websites im Browser zählen nicht dazu; sie lassen sich unter *Internet* sperren.
  - Mit 0 Minuten ist ein Programm oder eine Kategorie ganz gesperrt (im Vertrauensmodus bleibt es bei Hinweisen).
  - Gutschriften, Zeitkonto und genehmigte Anfragen erhöhen nur die Bildschirmzeit, nicht ein Programm-Limit – mehr
    Zeit gibt es, indem die Eltern das Limit ändern. Spiele begrenzt weiterhin das Spiele-Limit.

  > [!NOTE]
  > Limits für Programme braucht KidCTL ab Version 0.48 auf dem Rechner des Kindes; ältere Versionen setzen sie
  > nicht durch. Die Kategorie *KI* braucht Version 0.54. Die Karte nennt solche Rechner.

- **Ferien und Feiertage**: Ferienzeiträume tragt ihr einmal für die Familie unter *Einstellungen → Familie →
  Ferien & Feiertage* ein; an diesen Tagen gilt für jedes Kind seine **Ferienvorlage** (Kind → *Zeiten*, gleiche Felder wie
  die Wochenvorlage; solange sie nicht gespeichert ist, gilt auch in den Ferien die Wochenvorlage). Dort wählt ihr
  auch die **gesetzlichen Feiertage** (Deutschland, Österreich, Schweiz mit Bundesland bzw. Kanton oder nur
  landesweite): Ein Feiertag gilt wie ein wählbarer Wochentag (Standard Sonntag), in den Ferien aus der
  Ferienvorlage. Die Feiertage berechnet der Server selbst, ohne Abruf aus dem Internet. Der Tab *Zeiten* zeigt die
  Ferien- und Feiertage der nächsten 14 Tage. Neue Agenten braucht es dafür nicht.
- **Zeitkonto** (Kind → *Zeiten*, standardmäßig aus): Ein wählbarer Anteil (25, 50 oder 100 %) der an einem Tag
  nicht genutzten Minuten wandert aufs Konto und ist an den Folgetagen zusätzlich erlaubt – höchstens der eingestellte
  Wert pro Tag (5–120 min), das älteste Guthaben zuerst. Guthaben verfällt nach 1–14 Tagen, das Konto fasst höchstens
  das Dreifache des Tageswerts. Es zählt nur die Zeit pro Tag der Wochen- bzw. Ferienvorlage, nicht Gutschriften;
  Spiele-Limit, Zeitfenster und Sperrzeiten bleiben unverändert. Gutgeschrieben wird ab dem Tag nach dem Einschalten,
  Ausschalten löscht das Guthaben. Der Tab *Heute* zeigt, wie viel heute dazukommt und wie viel auf dem Konto ist.
  Das Guthaben eines Tages erreicht einen Rechner, sobald er verbunden ist, und gilt dann auch offline bis Tagesende;
  neue Agenten braucht es dafür nicht.
- **Aufgaben** (*Einstellungen → Familie → Aufgaben*): Aufgaben mit Minutenwert anlegen und den Kindern zuweisen, je Aufgabe
  „höchstens N× pro Tag“ oder „einmalig“, optional „zählt auch für Spiele“. Das Kind meldet über *Aufgabe erledigt …*
  im Tray-Menü, ihr bestätigt im Chat (Minuten anpassbar) oder lehnt ab. Die Gutschrift gilt für heute, nach dem Ende
  der heute erlaubten Zeit für morgen. Offene und bestätigte Meldungen zählen gegen „N× pro Tag“, abgelehnte nicht;
  offene Meldungen verfallen nach 7 Tagen. Unter Kind → *Zeiten* lässt sich eine Obergrenze je Tag einstellen. Auf
  dem Rechner des Kindes braucht es kidCTL 0.50 oder neuer.
- **Vertrauensmodus** (Kind → *Zeiten*): für ältere Kinder. Ist die Bildschirmzeit, die Spielzeit oder ein Limit für
  Programme aufgebraucht, wird nicht abgemeldet und nichts geschlossen: Das Kind bekommt Hinweise (vorher wie gewohnt,
  danach alle 15 min), ihr eine Push-Nachricht beim Überschreiten und noch einmal nach einer Stunde. *Heute* und die
  Übersicht zeigen die Überziehung. Zeitfenster, Sperrzeiten und „Jetzt sperren“ gelten weiter. Optional greift eine
  Notbremse: nach so vielen Minuten Überziehung wird doch abgemeldet bzw. geschlossen. Überziehung wird nicht vom
  nächsten Tag abgezogen. Auf dem Rechner des Kindes braucht es kidCTL 0.50 oder neuer, ältere melden weiter ab.
- **Familienpause** (Übersicht, ab zwei Kindern): sperrt alle Kinder gleichzeitig – für 30 Minuten, 1 Stunde oder bis zur
  Freigabe, nach einer Vorwarnzeit (Standard 1 Minute, 0 = sofort). Eine Dauer läuft auch ohne Internetverbindung ab;
  „Pause beenden“ erreicht nur Rechner, die gerade verbunden sind.
  - Mit dem Kästchen „Zählt nicht“-Programme erlaubt lassen bleibt das Kind angemeldet: Alles außer seinen „Zählt
    nicht“-Programmen (siehe unten) wird geschlossen, auch ohne Programmkontrolle. Browser gehören nie dazu,
    Lern-Websites gehen in der Pause also nicht. Die Bildschirmzeit steht in dieser Zeit; Zeitfenster, Sperrzeiten
    und ein aufgebrauchtes Kontingent gelten weiter.
  - Kinder ohne solche Programme werden ganz gesperrt. Bei Programmkontrolle „Sperren“ muss ein Programm zusätzlich
    freigegeben sein.
  - Einzelne Sperren bleiben unberührt: Ein mit „Jetzt sperren“ gesperrtes Kind bleibt ganz gesperrt, auch wenn die
    Pause endet. „Freigeben“ bei einem Kind hebt beides nur für dieses Kind auf.
  - Eine Nintendo Switch pausiert nur mit, wenn KidCTL sie steuert (siehe [Nintendo Switch](nintendo.de.md)).

  > [!NOTE]
  > Erlaubte Programme in der Familienpause brauchen KidCTL ab Version 0.54 auf dem Rechner des Kindes; ältere
  > Versionen sperren ganz. Die Karte nennt solche Rechner.
- **Zeit gutschreiben**: zusätzliche Minuten, ein längeres Zeitfenster oder zusätzliche Spielzeit für
  ein bestimmtes Datum. Verlängerungs- und Spielzeit-Anfragen aus der Tray-App lassen sich auch direkt
  im Chat genehmigen.
- **Programme**:
  - **Aus**
  - **Nur protokollieren**: zum Einstieg empfohlen, um zu sehen, was genutzt wird. Sperrt nichts,
    auch Programme aus dem Home starten. Ausnahme unter Linux: Aus `/tmp`, `/var/tmp` und `/dev/shm`
    startet auf dem ganzen Rechner nichts, unabhängig vom Modus.
  - **Sperren**: nur freigegebene Programme. Der Katalog füllt sich mit dem, was der Rechner
    meldet. Steam wird nur als Ganzes freigegeben.

  ![Programmkontrolle im Modus „Sperren“ mit Katalog nach Gruppen](img/de/programs.webp)

- **Zählt nicht** (Programmliste, Kästchen unter der App): Lern-Apps, Office und Ähnliches verbrauchen keine
  Bildschirmzeit, solange außer ihnen kein anderes Programm aus der Liste und kein Spiel geöffnet ist. Ein leerer
  Desktop zählt wie bisher, ebenso jeder geöffnete Browser. Das Zeitfenster und die Sperrzeiten gelten weiter; ist
  die Bildschirmzeit aufgebraucht, endet die Sitzung wie gewohnt. In der Statistik erscheinen die Programme
  weiterhin, die Tray-App zeigt dem Kind „Die Zeit läuft gerade nicht“.
  - Browser, Terminals, Dateimanager, Entwicklungswerkzeuge, Spiele-Launcher und Spiele lassen sich nicht
    ausnehmen – der Rechner des Kindes prüft das zusätzlich selbst.
  - Programme, die im Hintergrund laufen (z. B. Update-Hinweis, Cloud-Sync), gelten als geöffnet; bei Bedarf
    ebenfalls als „Zählt nicht“ markieren.
  - Unter Windows nur für Programme unter „Programme“ und Store-Apps, nicht für Programme im Benutzerordner.

  > [!NOTE]
  > „Zählt nicht“ braucht KidCTL ab Version 0.48 auf dem Rechner des Kindes; ältere Versionen zählen weiter jede
  > Minute. Die Seite „Programme“ nennt solche Rechner.

- **USB-Datenträger** (Seite „Programme“, Karte unten): sperrt für das Kind USB-Sticks, externe Festplatten,
  Speicherkarten, CD/DVD, Abbilder (ISO) und Handys. Neue Kinder sind gesperrt, bei Kindern von vor dem Update ist die
  Sperre aus, bis ihr sie einschaltet. Tastatur, Maus, Headset und Controller sind nie betroffen.
  - Steckt das Kind einen gesperrten Datenträger ein, bekommt es einen Hinweis mit *Freigabe anfragen*; ihr erlaubt
    oder lehnt im Chat ab. Unter *Einstellungen → Familie → Datenträger* stehen alle gesehenen Datenträger; dort erlaubt oder
    entzieht ihr sie für die ganze Familie. Erkannt wird ein Datenträger an seiner Seriennummer.
  - Auf erlaubten Datenträgern sind nur Dateien nutzbar, Programme bleiben gesperrt. Eine Steam-Bibliothek auf einer
    erlaubten Platte läuft über Steam weiter.
  - Die Sperre wirkt unabhängig von der Programmkontrolle. Ohne „Sperren“ lassen sich Programme aber weiter aus dem
    Internet laden; die Grenzen stehen unter [Grenzen und bekannte Lücken](limitations.de.md).

  > [!NOTE]
  > Die USB-Sperre braucht KidCTL ab Version 0.50 auf dem Rechner des Kindes. Die Seite „Programme“ nennt Rechner
  > mit älteren Versionen.

- **Internet** (Website-Filter):
  - **Aus**
  - **Whitelist**: nur Freigegebenes. Dafür gibt es Bundles wie YouTube, Wikipedia, Lern-Apps,
    Microsoft 365 oder KI-Chatbots (nur Assistenten wie ChatGPT, keine Begleiter-Bots wie Character.AI).
  - **Blacklist**: Sperrlisten, z. B. HaGeZi Multi + NSFW, plus eigene Sperren und Ausnahmen.
    - **KI-Chatbots** (unter „Gesperrte Dienste“, standardmäßig aus) sperrt ChatGPT, Gemini, Claude, Copilot, Perplexity,
      Grok, DeepSeek, Meta AI, Mistral, Poe, Duck.ai, Kimi, Qwen, Character.AI, Replika, JanitorAI und Chai.
    - Einen einzelnen Dienst erlaubt ihr trotzdem, indem ihr seine Adresse bei den Ausnahmen eintragt, z. B.
      `chatgpt.com`. Was erreichbar bleibt, steht unter [Grenzen](limitations.de.md#überall).
  - SafeSearch je Kind.
  - Eigene freigegebene bzw. gesperrte Domains: höchstens 1 000 je Feld.

  ![Website-Filter mit freigegebenen Diensten und eigenen Domains](img/de/web-filter.webp)

- **Statistik**: Nutzung der letzten 14 Tage und Zeit pro Programm.
- **Freigabe-Anfragen**: Wird ein Programm gesperrt, hat die Meldung beim Kind den Knopf
  „Freigabe anfragen“. Gesperrte Websites fragt das Kind über das Tray-Menü „Gesperrt – Freigabe
  anfragen …“ an. Die Anfrage erscheint im Chat (mit Push) mit **Dauerhaft erlauben**, **Nur heute**
  (gilt bis Mitternacht) oder **Ablehnen**. Dauerhafte Freigaben stehen danach in der Programm- bzw.
  Website-Liste und lassen sich dort zurücknehmen.

  ![Chat mit Freigabe- und Spielzeit-Anfrage](img/de/access-request.webp)

Je Gerät: Alarm, wenn das Gerät länger als X Stunden offline ist (Standard 48 h). Gibt es eine neuere kidCTL-Version,
stößt du das Update auf der Geräteseite per Knopf **Update** an ([Updates](updates.de.md#update-per-knopf)).

## Benachrichtigungen

Unter *Einstellungen → Benachrichtigungen* richtet jedes Elternteil für sich ein:

- **Push-Benachrichtigungen** je Gerät bzw. Browser, mit Test. Sie enthalten den vollen Text (Ende-zu-Ende
  verschlüsselt).
- **Weitere Kanäle**: bis zu fünf Kanäle über ntfy, Matrix oder einen eigenen Webhook, je Kanal mit Auswahl der
  Ereignisgruppen (Anfragen und Nachrichten, Alarme, Konto und Betrieb), Testnachricht und Status. Sie tragen nur die
  Art des Ereignisses und einen Link, keine Namen. Einrichtung: [Benachrichtigungen](notifications.de.md).
- **Nutzungsbericht per E-Mail** wöchentlich oder monatlich.

## Anmelden und Passkeys

Die Anmeldung hat zwei Schritte: erst E-Mail-Adresse und Passwort, dann der Code aus der Authenticator-App.
Bequemer geht es mit einem **Passkey**. Dann meldest du dich per Fingerabdruck, Gesicht oder Geräte-PIN an, ohne
Passwort und Code. Das Feld für die E-Mail-Adresse schlägt gespeicherte Passkeys vor, alternativ gibt es den Knopf
„Mit Passkey anmelden“.

- **Anlegen:** Profil → „Passkeys“. Zuerst bestätigst du kurz, dass du es bist: mit Passwort und Code oder mit einem
  vorhandenen Passkey. Die Bestätigung gilt 5 Minuten. Dann gibst du einen Namen ein und tippst auf „Passkey
  hinzufügen“. Auf diese Weise legst du auf Handy und Computer je einen an. Passkeys aus iCloud oder Google sind als
  „synchronisiert“ markiert.
- **Löschen** und das Ändern von Passwort oder Authenticator verlangen dieselbe frische Bestätigung. Bei jedem neuen
  oder gelöschten Passkey kommt eine Hinweis-Mail.
- **Wiederherstellung:** „Passwort vergessen“ und das Zurücksetzen des Authenticators entfernen alle Passkeys des
  Kontos. Sie müssen danach neu angelegt werden. „Alle Sitzungen beenden“ lässt Passkeys bestehen.
- Passwort und Authenticator bleiben immer als Weg zur Anmeldung erhalten, auch ohne JavaScript.

> [!NOTE]
> Passkeys sind an die Adresse des Servers gebunden (z. B. `kids.example.org`). Zieht der Server auf eine andere
> Domain um, müssen alle Passkeys neu angelegt werden.

## Sprache

KidCTL spricht Deutsch, Englisch und Spanisch. Eltern wählen die Sprache im Profil (Standard: Browsersprache).
Auf dem Kinderrechner gilt die Sprache der Desktop-Sitzung des Kindes (Plasma: Systemeinstellungen →
Region & Sprache; GNOME: Einstellungen → System → Region & Sprache), vor der Anmeldung unter GNOME
die dort gewählte Sprache, sonst die Systemsprache aus `/etc/locale.conf`. Alles, was mit `de` beginnt,
ergibt Deutsch, `es` (auch `es-AR`, `es-MX`, `es-419`) Spanisch; alles andere Englisch.

## Feature vorschlagen

Einstellungen → Info → „Feature vorschlagen“ (im gehosteten Betrieb auch auf der Seite *Support*): Titel (höchstens 120
Zeichen), Kategorie, Beschreibung (höchstens 5000 Zeichen) und optional, wie wichtig dir der Wunsch ist. Der Vorschlag
geht per E-Mail an das Entwicklungsteam. Deine E-Mail-Adresse geht nur mit, wenn du „Rückfragen erlaubt“ anhakst;
dafür braucht dein Profil eine bestätigte Adresse. Jedes Elternteil kann bis zu 5 Vorschläge am Tag schicken.

> [!NOTE]
> Beim Self-Hosting ist die Funktion aus, bis `FEATURE_REQUEST_EMAIL` gesetzt ist
> ([Server](server.de.md#konfiguration-env)). Ohne den Eintrag verlässt kein Vorschlag den Server.
