# Bildschirmzeit am Windows-PC ohne Microsoft-Konto

Bildschirmzeit unter Windows 10 und 11 begrenzen, auch mit lokalem Konto: Schritt für Schritt mit KidCTL, ohne
Microsoft-Konto für das Kind und ohne Cloud.

## Warum ein lokales Konto reicht

KidCTL ordnet ein Windows-Konto über seine Windows-Kennung (SID) einem Kind zu. Ob es ein lokales Konto oder ein
Microsoft-Konto ist, spielt dafür keine Rolle. Die Regeln liegen auf eurem eigenen KidCTL-Server, nicht bei Microsoft.
Unterstützt werden Windows 10 (22H2) und Windows 11 (ab 23H2), x64, Home und Pro.

## Schritt für Schritt

1. **KidCTL-Server** einrichten ([Installation](installation.de.md)) – oder einen vorhandenen nutzen.
2. **Konto für das Kind** anlegen: Einstellungen → Konten → Andere Benutzer, als *Standardbenutzer*. Ein lokales Konto
   genügt. Administratoren schränkt KidCTL nie ein.
3. **Kind in der Weboberfläche anlegen** und unter „Geräte“ → „Gerät hinzufügen“ einen Kopplungscode erzeugen.
4. **KidCTL installieren:** den Installer als Administrator ausführen, Server-Adresse und Kopplungscode eingeben
   (Details: [Kinderrechner (Windows)](child-windows.de.md)).
5. **Konto zuordnen:** in der Weboberfläche beim Gerät unter „Benutzer-Zuordnung“ das Windows-Konto dem Kind zuordnen.
6. **Bildschirmzeit festlegen:** beim Kind unter *Zeiten* Tageskontingent und erlaubte Zeitfenster je Wochentag,
   optional Sperrzeiten, Ferien und ein Spiele-Limit ([Einstellungen im WebUI](webui.de.md)).

## Was am Rechner passiert

- Die Tray-App zeigt dem Kind die Restzeit; kurz vor Ende kommt eine Vorwarnung, danach wird es abgemeldet.
- Außerhalb der erlaubten Zeit deaktiviert KidCTL das Konto – die Anmeldung ist mit jeder Anmeldeart gesperrt, auch im
  abgesicherten Modus.
- Das Kind kann über die Tray-App um mehr Zeit bitten; ihr genehmigt im Chat der Weboberfläche.
- Auf Wunsch kommen Programmkontrolle, Website-Filter, Spiele-Limit und USB-Sperre dazu.

## Grenzen

- Der Installer ist noch nicht signiert; Windows SmartScreen fragt beim ersten Start nach
  ([Code-Signatur](code-signing.de.md)).
- Ohne Firmware-Passwort lässt sich jede Sperre über einen USB-Stick umgehen ([Härtung](hardening.de.md)).
- Weitere Punkte: [Grenzen und bekannte Lücken](limitations.de.md#windows).

Wer bisher Microsoft Family Safety nutzt, findet den Umstieg unter
[Umstieg von Microsoft Family Safety](migrate-family-safety.de.md).
