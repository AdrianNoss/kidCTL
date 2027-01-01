"""Kurzfassung der Änderungen je Version für Eltern (Hinweis „Neu in Version …“ auf der Übersicht, Info-Abschnitt).

Bei jedem Release oben einen Eintrag ergänzen: Version wie in ``agent/kidctl_agent/__init__.py`` (ein Test prüft das),
Datum, 2–4 kurze Stichpunkte je Sprache, für Eltern formuliert (nicht der technische Changelog). Der oberste Eintrag ist
die Version des laufenden Servers."""

RELEASES: list[dict] = [
    {
        "version": "0.53.3",
        "date": "2027-01-01",
        "de": [
            "Sicherheitsupdate für Server und Agenten (Linux und Windows) – bitte beides aktualisieren.",
            "Push-Benachrichtigungen: höchstens 10 Geräte je Elternteil; beim elften entfällt das älteste.",
        ],
        "en": [
            "Security update for the server and the agents (Linux and Windows) – please update both.",
            "Push notifications: at most 10 devices per parent; the eleventh replaces the oldest.",
        ],
    },
    {
        "version": "0.53.2",
        "date": "2026-12-31",
        "de": [
            "Sicherheitsupdate für den Agenten unter Linux – bitte die Kinderrechner aktualisieren.",
        ],
        "en": [
            "Security update for the agent on Linux – please update all child computers.",
        ],
    },
    {
        "version": "0.53.1",
        "date": "2026-12-15",
        "de": [
            "kidCTL spricht jetzt auch Spanisch: Weboberfläche, E-Mails, Push und alles, was euer Kind sieht. "
            + "Danke an Catriel Müller.",
            "Windows: Hinweise auf dem Kinderrechner erscheinen in der Sprache des Kindes statt immer auf Deutsch.",
            "Der Knopf „Verlängerung anfordern“ in den Warnungen folgt ebenfalls der Sprache des Kindes.",
        ],
        "en": [
            "kidCTL now also speaks Spanish: web interface, emails, push and everything your child sees. "
            + "Thanks to Catriel Müller.",
            "Windows: notifications on the child's computer appear in the child's language instead of always in German.",
            "The “Request more time” button in warnings also follows the child's language.",
        ],
    },
    {
        "version": "0.53.0",
        "date": "2026-12-10",
        "de": [
            "Fertiges Server-Image: kidCTL startet mit docker compose pull und up -d, Updates genauso.",
            "Die signierten Pakete für alle Kinderrechner (Linux und Windows) sind im Image enthalten – euer Server "
            + "liefert sie direkt aus, ein eigener Bau-Rechner ist nicht mehr nötig.",
            "Unter Geräte hinzufügen steht jetzt, wer die Pakete signiert hat, samt Fingerabdruck.",
        ],
        "en": [
            "Prebuilt server image: kidCTL starts with docker compose pull and up -d, updates work the same way.",
            "The signed packages for all children's computers (Linux and Windows) are included in the image – your "
            + "server delivers them directly, no build computer of your own needed.",
            "Add device now shows who signed the packages, including the fingerprint.",
        ],
    },
    {
        "version": "0.52.1",
        "date": "2026-12-09",
        "de": [
            "Der Server ist besser abgesichert: aktuelle Sicherheitsupdates im Docker-Image, zusätzlicher Schutz-Header.",
            "Ungültige Adressen zeigen „Nicht gefunden“ statt einer Fehlerseite.",
        ],
        "en": [
            "Better-protected server: current security updates in the Docker image, an additional protective header.",
            "Invalid addresses show “Not found” instead of an error page.",
        ],
    },
    {
        "version": "0.52.0",
        "date": "2026-12-07",
        "de": [
            "Benachrichtigungen zusätzlich über ntfy, Matrix oder einen eigenen Webhook, je Elternteil unter "
            "Einstellungen → Benachrichtigungen.",
            "Neue Plattformen: Kinderrechner mit Fedora und openSUSE (neu – Rückmeldungen willkommen).",
            "Alle Änderungen jeder Version stehen jetzt im öffentlichen Changelog (Link „Alle Änderungen“ unter "
            "Einstellungen → Info).",
        ],
        "en": [
            "Notifications also via ntfy, Matrix or your own webhook, per parent under Settings → Notifications.",
            "New platforms: children's computers with Fedora and openSUSE (new – feedback welcome).",
            "Every change of each version is now in the public changelog (“All changes” link under "
            "Settings → About).",
        ],
    },
    {
        "version": "0.51.0",
        "date": "2026-12-06",
        "de": [
            "Aufgaben: Das Kind meldet erledigte Aufgaben in der Kinder-App, ihr bestätigt und schreibt Zeit gut "
            "(Einstellungen → Familie).",
            "Vertrauensmodus für ältere Kinder: Ist die Zeit um, gibt es nur Hinweise statt einer Abmeldung. "
            "USB-Sticks und externe Festplatten lassen sich je Kind sperren.",
            "Nintendo Switch (experimentell): Die Switch-Zeit zählt jetzt ins Kontingent; auf Wunsch steuert kidCTL "
            "Limit und Sperre der Konsole.",
            "Die Einstellungen sind in Reiter aufgeteilt: Familie, Benachrichtigungen, Konto & Daten, Info.",
        ],
        "en": [
            "Chores: the child reports finished chores in the child app, you confirm and add time (Settings → Family).",
            "Trust mode for older children: when time is up, there are only notices instead of a logout. USB sticks "
            "and external drives can be blocked per child.",
            "Nintendo Switch (experimental): Switch time now counts towards the quota; if you like, kidCTL controls "
            "the console’s limit and lock.",
            "Settings are split into tabs: Family, Notifications, Account & data, Info.",
        ],
    },
    {
        "version": "0.49.0",
        "date": "2026-11-30",
        "de": [
            "Nintendo Switch (experimentell): Spielzeit, Spiele und Restzeit der Switch beim Kind unter „Heute“ und "
            "in der Statistik; Einrichtung unter Einstellungen → Nintendo Switch. Nur Anzeige, zählt nicht ins "
            "Kontingent.",
            "Die Switch-Konsolen erscheinen auch in der Geräteübersicht.",
            "Feature vorschlagen: Ideen für neue Funktionen direkt aus der Weboberfläche an das Entwicklungsteam "
            "schicken.",
        ],
        "en": [
            "Nintendo Switch (experimental): the Switch’s play time, games and remaining time for the child under "
            "“Today” and in the statistics; set up under Settings → Nintendo Switch. Display only, doesn’t count "
            "towards the quota.",
            "The Switch consoles also appear in the device overview.",
            "Suggest a feature: send ideas for new features to the development team right from the web interface.",
        ],
    },
    {
        "version": "0.48.0",
        "date": "2026-11-26",
        "de": [
            "Limit je Programm oder Kategorie: eigenes Tageslimit z. B. für Browser, Chat, Musik und Video oder "
            "ein einzelnes Programm, unter Kind → Zeiten.",
            "„Zählt nicht“: Ausgewählte Lern- und Office-Programme verbrauchen keine Bildschirmzeit (Kind → Programme).",
            "Zeitkonto: Nicht genutzte Minuten lassen sich teilweise auf die nächsten Tage übertragen.",
            "Programme auf USB-Sticks lassen sich nicht mehr freigeben; Sperrzeiten sind auf der Zeiten-Seite "
            "einklappbar.",
        ],
        "en": [
            "Limit per app or category: a separate daily limit, e.g. for the browser, chat, music and video or a "
            "single app, under child → Times.",
            "“Doesn't count”: selected learning and office apps don't use up screen time (child → Apps).",
            "Time bank: part of the unused minutes can be carried over to the next days.",
            "Apps on USB sticks can no longer be allowed; blocked times can be collapsed on the Times page.",
        ],
    },
    {
        "version": "0.47.0",
        "date": "2026-11-23",
        "de": [
            "Ferien und Feiertage: Ferienzeiträume und eine eigene Ferienvorlage je Kind; gesetzliche Feiertage "
            "(Deutschland, Österreich, Schweiz) gelten wie ein gewählter Wochentag.",
            "Sperrzeiten (z. B. Schule, Abendessen) und erlaubte Zeiten über Mitternacht unter Kind → Zeiten.",
            "Linux: Spiele aus Lutris und Bottles erscheinen mit ihrem Namen.",
            "Schreibt das Kind zu viele Nachrichten in kurzer Zeit, sagt ihm die Tray-App jetzt Bescheid.",
        ],
        "en": [
            "School holidays and public holidays: holiday periods and a separate holiday schedule per child; public "
            "holidays (Germany, Austria, Switzerland) count as a weekday of your choice.",
            "Blocked times (e.g. school, dinner) and allowed hours past midnight under child → Times.",
            "Linux: games from Lutris and Bottles show up with their names.",
            "If the child sends too many messages in a short time, the tray app now tells them.",
        ],
    },
    {
        "version": "0.46.1",
        "date": "2026-11-23",
        "de": [
            "Linux: Im Modus „Nur protokollieren“ starten Programme aus dem Home- und Spieleordner wieder; "
            "gesperrt wird nur noch im Modus „Sperren“.",
            "Aktualisierte Server-Bibliotheken.",
        ],
        "en": [
            "Linux: in “Monitor only” mode, programs from the home and game folders start again; "
            "blocking only happens in “Block” mode.",
            "Updated server libraries.",
        ],
    },
    {
        "version": "0.46.0",
        "date": "2026-11-22",
        "de": [
            "Update per Knopf: Auf der Geräteseite lässt sich kidCTL auf dem Kinderrechner direkt aktualisieren "
            "(einmalig muss jeder Rechner noch von Hand auf 0.46 gebracht werden).",
            "Unter Einstellungen → Info stehen Version und Links; auch die Tray-App hat einen Punkt „Info“.",
            "Nach jedem Update zeigt die Übersicht einmalig, was neu ist.",
        ],
        "en": [
            "Update button: kidCTL on a child computer can be updated right from the device page "
            "(each computer has to be brought to 0.46 by hand once).",
            "Settings → About shows the version and links; the tray app has an “About” entry as well.",
            "After each update, the overview shows once what is new.",
        ],
    },
    {
        "version": "0.45.2",
        "date": "2026-11-22",
        "de": [
            "Sicherheitsupdate für den Webfilter unter Linux – bitte die Agenten aktualisieren.",
            "Die Programme eines Kindes erscheinen als Kacheln, Spiele gesammelt unter „Spiele“.",
            "Die Tray-App unter Windows zeigt das KidCTL-Symbol in Titel- und Taskleiste.",
        ],
        "en": [
            "Security update for the web filter on Linux – please update the agents.",
            "A child's programs are shown as tiles, games are grouped under “Games”.",
            "The tray app on Windows shows the KidCTL icon in the title bar and taskbar.",
        ],
    },
]
