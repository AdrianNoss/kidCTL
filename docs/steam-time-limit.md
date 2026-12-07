# Limit Steam play time

Limit your children's Steam play time on Windows and Linux: with a separate game limit next to screen time, a warning
and requests for more play time.

## How the game limit works

- In the child's weekly template you set, per day, how many minutes of it may be games ("of which games").
- The games themselves count, not the launcher: Steam may stay open without using up play time.
- 5 and 1 minute before the end there is a warning, then games are closed. The rest of the computer stays usable as
  long as screen time is left.
- The child asks for more play time via the tray app; you approve it in the chat of the web interface.
- The statistics show play time per game.

![Weekly template with time windows and "of which games"](img/en/game-limit.webp)

## Which launchers KidCTL detects

| System | Launchers |
|---|---|
| Windows | Steam, Epic Games, EA app, GOG Galaxy, Battle.net, Ubisoft Connect, Store games, games from launchers such as Wargaming |
| Linux | Steam, Heroic (GOG, Epic, Amazon), Lutris and Bottles (Windows games via Wine) |

You can mark other apps, such as Roblox or the Minecraft launcher, as "game" in the app list; they then count towards
the game limit too.

## Setup

1. Set up KidCTL on the child's computer: [Child's computer (Windows)](child-windows.md) or
   [Child's computer (Linux)](child-linux.md).
2. In the web interface, enter the "of which games" value per day under *Times* for the child. Empty means: no
   separate game limit.
3. On Linux each child's Steam library lives under `/srv/steam/<child>`; what to keep in mind is described under
   [Games](games.md#steam).

Details on all time rules: [Settings in the web interface](webui.md).
