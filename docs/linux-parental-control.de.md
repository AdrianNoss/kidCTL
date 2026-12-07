# Kindersicherung unter Linux

Kindersicherung für Ubuntu, Linux Mint, Debian, Arch, Fedora und openSUSE: Was KidCTL auf dem Linux-Rechner eures
Kindes regelt, welche Desktops es unterstützt und wo die Grenzen liegen.

## Was KidCTL unter Linux kann

- **Bildschirmzeit:** Tageskontingent je Kind, erlaubte Zeitfenster, Sperrzeiten (z. B. während der Schule), Ferien
  und Feiertage, Zeitkonto. Ist die Zeit um, kommt eine Vorwarnung und danach die Abmeldung.
- **Login-Sperre:** Außerhalb der erlaubten Zeit kann sich das Kind nicht anmelden.
- **Programme:** Erst protokollieren, dann nur freigegebene Programme erlauben – auch Flatpak- und Snap-Apps.
  Limits je Programm oder Kategorie, z. B. für den Browser.
- **Spiele:** eigenes Spiele-Limit für Steam, Heroic, Lutris und Bottles ([Spiele](games.de.md)).
- **Website-Filter:** DNS-Filter für alle Browser, mit Whitelist oder Sperrlisten und SafeSearch.
- **USB-Datenträger:** Sticks und externe Festplatten nur nach Freigabe der Eltern.
- **Tray-App:** Das Kind sieht Restzeit und Regeln, fragt nach mehr Zeit oder einer Freigabe und chattet mit den
  Eltern.

Alle Regeln stellt ihr in der Weboberfläche ein, auch vom Handy ([Einstellungen im WebUI](webui.de.md)). Ist der
Rechner offline, gelten die zuletzt bekannten Regeln weiter.

## Unterstützte Systeme und Desktops

| System | Desktop |
|---|---|
| Arch Linux | KDE Plasma oder GNOME (Wayland) |
| Debian 13, Ubuntu 24.04/26.04, Kubuntu, Linux Mint, Pop!_OS | GNOME oder KDE Plasma (Wayland) |
| Fedora | KDE Plasma oder GNOME |
| openSUSE Tumbleweed, Leap 16 | KDE Plasma (GNOME ohne Tray-Symbol) |

Andere Desktops (z. B. Cinnamon, XFCE) und X11 werden nicht unterstützt. Fedora und openSUSE sind neu und bisher nur in
Test-VMs geprüft.

## Einrichten in Kürze

1. KidCTL-Server einrichten ([Installation](installation.de.md)) – oder einen vorhandenen nutzen.
2. Für jedes Kind ein normales Benutzerkonto ohne Administratorrechte anlegen. Konten in `sudo`, `wheel` oder `admin`
   schränkt KidCTL nie ein.
3. Paketquelle einrichten, Paket installieren und den Rechner koppeln: [Kinderrechner (Linux)](child-linux.de.md).
4. In der Weboberfläche die Konten den Kindern zuordnen und Regeln festlegen.

Updates kommen danach mit dem normalen Systemupdate.

## Ehrliche Grenzen

- **Physischer Zugriff:** Wer vom USB-Stick (Live-System) startet oder im Bootmenü etwas ändert, umgeht jede
  Software-Sperre. Dagegen hilft die [Härtung](hardening.de.md): Firmware- und Bootloader-Passwort, root sperren.
- **Keine Leerlauferkennung:** Die Zeit läuft, solange das Kind angemeldet ist.
- Weitere Einschränkungen je Desktop und Distribution stehen unter
  [Grenzen und bekannte Lücken](limitations.de.md#linux).
