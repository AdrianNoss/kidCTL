# Spielzeit für Steam begrenzen

Steam-Spielzeit für Kinder begrenzen, unter Windows und Linux: mit eigenem Spiele-Limit neben der Bildschirmzeit,
Vorwarnung und Anfragen für mehr Spielzeit.

## So funktioniert das Spiele-Limit

- In der Wochenvorlage des Kindes legt ihr je Tag fest, wie viele Minuten davon Spiele sein dürfen („davon Spiele“).
- Gezählt werden die Spiele selbst, nicht der Launcher: Steam darf offen sein, ohne Spielzeit zu verbrauchen.
- 5 und 1 Minute vor Ende kommt eine Vorwarnung, danach werden Spiele geschlossen. Der restliche Rechner bleibt
  nutzbar, solange Bildschirmzeit übrig ist.
- Das Kind fragt über die Tray-App nach mehr Spielzeit; ihr genehmigt im Chat der Weboberfläche.
- Die Statistik zeigt die Spielzeit je Spiel.

![Wochenvorlage mit Zeitfenstern und „davon Spiele“](img/de/game-limit.webp)

## Welche Launcher KidCTL erkennt

| System | Launcher |
|---|---|
| Windows | Steam, Epic Games, EA app, GOG Galaxy, Battle.net, Ubisoft Connect, Store-Spiele, Spiele aus Launchern wie Wargaming |
| Linux | Steam, Heroic (GOG, Epic, Amazon), Lutris und Bottles (Windows-Spiele über Wine) |

Weitere Apps, etwa Roblox oder der Minecraft-Launcher, markiert ihr in der Programmliste als „Spiel“; dann zählen sie
ebenfalls zum Spiele-Limit.

## Einrichten

1. KidCTL auf dem Rechner des Kindes einrichten: [Kinderrechner (Windows)](child-windows.de.md) bzw.
   [Kinderrechner (Linux)](child-linux.de.md).
2. In der Weboberfläche beim Kind unter *Zeiten* den Wert „davon Spiele“ je Tag eintragen. Leer heißt: kein eigenes
   Spiele-Limit.
3. Unter Linux liegt die Steam-Bibliothek jedes Kindes unter `/srv/steam/<Kind>`; was dabei zu beachten ist, steht unter
   [Spiele](games.de.md#steam).

Details zu allen Zeitregeln: [Einstellungen im WebUI](webui.de.md).
