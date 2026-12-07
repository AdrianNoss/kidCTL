# Umstieg von Microsoft Family Safety

Alternative zu Microsoft Family Safety für Windows-PCs: Was Microsoft angekündigt hat, ob KidCTL für eure Familie
passt und wie ihr eure Regeln Schritt für Schritt übertragt.

## Was sich ändert

> [!NOTE]
> Stand: Microsoft Learn, abgerufen am 7. Dezember 2026. Quellen unten unter [Quellen](#quellen).

- Microsoft hat die **Family-Safety-App für Windows** im November 2026 als *deprecated* (abgekündigt) eingestuft. Sie
  soll in einer künftigen Windows-Version entfernt werden; ein Datum nennt Microsoft dort nicht.
- Der **Dienst** Family Safety bleibt: Laut Microsoft verwaltet ihr ihn weiter über die Family-Safety-App fürs Handy
  oder im Webportal [account.microsoft.com/family](https://account.microsoft.com/family).
- Abgekündigt heißt laut Presse: Die App funktioniert vorerst weiter, wird aber nicht mehr weiterentwickelt und kann in
  einer späteren Windows-Version entfallen (gHacks).
- Laut Presseberichten soll die Windows-App Ende 2027 entfallen (TechRepublic, TechJournal). Microsoft selbst nennt auf
  seiner Liste nur „eine künftige Windows-Version“ – das Datum ist von Microsoft dort nicht bestätigt.

Für eure Familie ändert sich also **nichts sofort**: Die Regeln bleiben im Microsoft-Dienst gespeichert und gelten
weiter. Einen Umstieg könnt ihr in Ruhe planen.

## Passt KidCTL für euch?

KidCTL ist eine selbst gehostete Kindersicherung für **Windows und Linux**: Die Regeln liegen auf eurem eigenen Server,
nicht in einer Cloud. Das Kind sieht in der Tray-App, welche Regeln gelten und wie viel Zeit bleibt. Die linke Spalte
fasst Microsofts eigene Beschreibung von Family Safety zusammen.

| Family Safety (laut Microsoft) | KidCTL |
|---|---|
| Bildschirmzeit für Geräte (Windows, Xbox) | Tageskontingent je Kind, Zeitfenster, Sperrzeiten, Zeitkonto, Ferien und Feiertage |
| Zeitlimits für Apps und Spiele | Programm-Whitelist, Limits je Programm oder Kategorie, Spiele-Limit |
| Web- und Suchfilter in Microsoft Edge (andere Browser werden blockiert) | DNS-Filter für alle Browser, SafeSearch |
| Kind fragt nach mehr Bildschirmzeit | Anfragen für Zeit, Programme und Websites sowie Chat in der Tray-App |
| Aktivitätsberichte | Statistik der letzten 14 Tage, Nutzungsbericht per E-Mail |
| Xbox und Android | **nicht abgedeckt** – dafür bleibt Family Safety (Android auch Google Family Link) |

KidCTL passt, wenn ihr Windows- oder Linux-Rechner der Kinder steuern wollt, die Daten bei euch bleiben sollen und ihr
einen kleinen Server (oder die gehostete Variante, sobald verfügbar) betreiben könnt. KidCTL passt **nicht**, wenn es
euch vor allem um Xbox oder Android-Handys geht. Beides lässt sich kombinieren: KidCTL für den PC,
Family Safety für Xbox und Handy. Die Grenzen von KidCTL stehen unter [Grenzen und bekannte Lücken](limitations.de.md).

## Vorbereitung

Notiert vor dem Umstieg die aktuellen Regeln aus Family Safety (Webportal oder Handy-App), am besten je Kind in einer
kleinen Liste:

- Bildschirmzeit je Wochentag und erlaubte Uhrzeiten
- Limits für einzelne Apps und Spiele
- blockierte und ausdrücklich erlaubte Websites
- Ausnahmen, die ihr regelmäßig gewährt (z. B. mehr Zeit am Wochenende)

## KidCTL einrichten

Die Einrichtung steht in eigenen Anleitungen; hier nur die Reihenfolge:

1. Server aufsetzen: [Installation](installation.de.md) und [Server](server.de.md).
2. Kinder in der Weboberfläche anlegen.
3. Windows-Rechner koppeln: [Kinderrechner (Windows)](child-windows.de.md).

## Regeln übertragen

| In Family Safety | In KidCTL |
|---|---|
| Bildschirmzeit je Tag | Kind → *Zeiten*: Wochenvorlage mit Tageskontingent je Tag ([Einstellungen im WebUI](webui.de.md)) |
| erlaubte Uhrzeiten | Kind → *Zeiten*: Zeitfenster und bis zu drei Sperrzeiten je Tag |
| Zeitlimit für eine App | Kind → *Zeiten*: Limit für ein Programm oder eine Kategorie |
| Zeitlimit für Spiele | Wochenvorlage: „davon Spiele“ ([Spiele](games.de.md)) |
| blockierte Apps | Programme im Modus „Sperren“ – nur freigegebene Programme starten |
| Webfilter und blockierte Websites | Internet: Whitelist mit Diensten oder Blacklist mit Sperrlisten, eigene Domains, SafeSearch |
| Anfragen des Kindes | kommen im Chat an (mit Push), Freigabe mit einem Klick |

![Wochenvorlage mit Zeitfenstern und „davon Spiele“](img/de/game-limit.webp)

Unser Tipp: Programme zuerst eine Woche auf **Nur protokollieren** stellen. So seht ihr, was das Kind nutzt, bevor ihr
auf „Sperren“ umstellt.

## Doppelte Regeln vermeiden

Laufen Family Safety und KidCTL auf demselben Rechner, greifen zwei Systeme: Das Kind wird womöglich von beiden
gesperrt, und Anfragen landen an zwei Stellen. Schaltet deshalb für den Windows-Rechner die Bildschirmzeit- und
Inhaltsregeln in Family Safety aus oder verwaltet das Kind dort für dieses Gerät nicht mehr. Das geht im Webportal
[account.microsoft.com/family](https://account.microsoft.com/family) oder in der Family-Safety-App; die genauen
Schritte beschreibt Microsofts Hilfe. Regeln für Xbox und Android könnt ihr in Family Safety lassen.

## Kontotyp

KidCTL funktioniert mit **lokalen Konten** und mit **Microsoft-Konten**: Die Zuordnung zum Kind erfolgt über die
Windows-Kennung des Kontos (SID), in der Weboberfläche steht bei Microsoft-Konten die E-Mail-Adresse. Ein Wechsel auf
ein lokales Konto ist nicht nötig. Das Kinderkonto muss ein Standardbenutzer sein – Administratoren schränkt KidCTL nie
ein.

> [!NOTE]
> Mit Microsoft-Konten ist KidCTL bisher nur in Test-VMs geprüft, noch nicht auf echter Hardware. Rückmeldungen sind
> willkommen.

## Prüfen

1. Das Kind meldet sich am Windows-Rechner an.
2. Die Tray-App zeigt die Restzeit; das Gerät steht in der Weboberfläche als verbunden.
3. Testsperre: In der Weboberfläche beim Kind **Jetzt sperren** wählen – der Rechner wird gesperrt –, danach wieder
   freigeben.
4. Eine gesperrte Website aufrufen und die Freigabe-Anfrage über die Tray-App testen.

## Quellen

Alle Quellen abgerufen am 7. Dezember 2026.

- Microsoft Learn: [Deprecated features for Windows client](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features),
  Eintrag „Family Safety app“, abgekündigt November 2026 (Primärquelle).
- Microsoft: [Microsoft Family Safety](https://www.microsoft.com/microsoft-365/family-safety) – Funktionsbeschreibung
  (Primärquelle).
- gHacks, 25. November 2026: [Microsoft Deprecates Bluetooth File Transfers and the Family Safety App in Windows 11](https://www.ghacks.net/2026/11/25/microsoft-deprecates-bluetooth-file-transfers-and-the-family-safety-app-in-windows-11/)
  (Presse).
- TechRepublic, 25. November 2026: [Microsoft Plans to Remove Two More Windows Features](https://www.techrepublic.com/article/news-windows-bluetooth-mtp-family-safety-deprecation/)
  (Presse; nennt Ende 2027).
- TechJournal, aktualisiert 26. November 2026: [Microsoft Will Retire the Family Safety App From Windows](https://techjournal.org/windows-family-safety-app-retiring)
  (Presse; nennt Ende 2027).
