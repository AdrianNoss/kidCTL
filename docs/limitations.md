# Limitations and known gaps

KidCTL makes it hard for children to get around the rules – but there is no such thing as complete security. This
page openly lists what KidCTL deliberately doesn't do and where known gaps are. It is the complete list; the short
version is in the README.

> [!NOTE]
> What is listed here does not count as a security vulnerability under the [security policy](../SECURITY.md). Please report new
> ways in which a child without admin rights gets around the time limit, app control or web filter confidentially.

## Everywhere

- **Physical access:** without [hardening](hardening.md), every lock can be bypassed, e.g. with a
  USB stick or via the boot menu. KidCTL itself only protects the running system.
- **No idle detection:** screen time keeps running as long as the child is signed in – even if they're
  not doing anything.
- **"Doesn't count" by open apps:** KidCTL sees which apps are running, not which window is in front. Apps outside
  the app list (e.g. downloaded portable apps) are not recognised as "another app" – except browsers. Without app
  control set to "Block", a child can use such an app next to a learning app without time running. KidCTL does not
  check what an exempted app itself shows (e.g. embedded web content).
- **Family pause with allowed apps:** KidCTL closes everything else only after it has started; an app may flash up
  briefly. KidCTL does not check what an allowed app itself shows (e.g. embedded web content). Without app control set
  to "Block", its additional protection (no execution from the user folder) is missing during the pause. To be
  completely sure, pause without allowed apps.
- **Program limits by name and category:** a program limit recognises the app by its file or by its category in
  the app list, browsers also by program name. A renamed portable browser or an app without a matching category (on
  Windows it is estimated from the name) is not covered by the category; app control set to "Block" helps here.
  Websites in the browser (e.g. web chat) only count towards the *Browser* limit, not *Chat*.
- **AI category:** The *AI* limit only applies to known AI programs, recognised by fixed identifiers. Renamed and unknown
  programs, GPT4All on Windows and AI tools in the terminal are not covered. KidCTL does not measure time on AI
  websites; they can only be blocked or allowed.
- **Blocking AI chatbots:** The addresses of known services are blocked, new or small providers are not. AI answers in
  Google, Bing and DuckDuckGo, AI features in browsers and Windows, AI in other apps (e.g. Snapchat or WhatsApp) and
  Microsoft 365 Copilot (`m365.cloud.microsoft`) remain available, because they run under the same addresses as the rest
  of the service. The Copilot website partly sends you there for the chat – to block Copilot completely, also add
  `m365.cloud.microsoft` to the blocked domains (this also blocks the Microsoft 365 start page).
- **USB sticks and external drives:** without the setting "Block USB drives", KidCTL doesn't restrict mounting them.
  Programs on them are then only blocked by app control set to "Block", and only after they start (on Windows it
  checks every 0.5 seconds). Libraries that an allowed program loads from the drive are not blocked. Programs on
  removable drives can't be allowed because the child can swap their contents. Games from an allowed launcher (e.g. a
  Steam library on an allowed USB drive) and Store apps on external drives keep working. On Windows, Thunderbolt drives
  (NVMe) don't count as removable drives.
- **Blocking USB drives is a hurdle, not security:** KidCTL recognises allowed drives by their serial number; some
  sticks can be reprogrammed with vendor tools, and cheap sticks often share one serial number (those can't be
  allowed). Network shares, cloud folders and downloads are not covered – only app control set to "Block" helps
  against those. The agent detects newly plugged drives every 5 seconds.
- **VPN and fixed IP addresses:** the web filter works via DNS (name resolution). Anyone who opens a website directly
  by its IP address (including DNS-over-HTTPS via an IP address) or uses a VPN with fixed
  IP addresses bypasses it. VPNs are not actively detected.
- **Steam:** allowing Steam effectively allows everything that can be started via Steam – including via
  "Add a Non-Steam Game". The Steam library belongs to the child (Steam updates itself); Steam can only be
  controlled as a whole. Steam and Heroic offer no control of individual games.
- **Block list exceptions:** an exception doesn't apply to more specific entries of a block list (example: exception
  `example.com`, the list blocks `ads.example.com` – that stays blocked).
- **Chat:** no pictures or files, no read receipts.
- **Family deleted, device removed:** An agent that is not connected at that moment doesn't learn about it and
  keeps applying the last saved rules until it is uninstalled. Connected agents lift all restrictions when the family
  is deleted.
- **School holidays and public holidays offline:** The computer knows the rules for the next 7 days (school
  holidays and public holidays included). If it has no connection to the server for more than 6 days, that week
  repeats – the start or end of school holidays and public holidays after that only take effect once it is
  connected again.
- **Time bank and offline use:** The server calculates the balance from the reported usage. A computer without a
  connection gets no new balance. If a computer reports the usage of past days only days later, too much balance
  may have applied in the meantime; after that it is recalculated.
- **No browsing history:** KidCTL deliberately doesn't store which allowed websites were visited – only what
  was blocked.
- **Server in a shared Docker network:** login locks and `ADMIN_ALLOW_NETS` use the address reported by Traefik,
  provided the connection comes from `TRUSTED_PROXIES` (default: private networks). Other containers in the same
  network can then pose as any address; the only remedy is to set `TRUSTED_PROXIES` to the address of the Traefik
  container (see [Server](server.md)).
- **Nintendo Switch:** KidCTL only sees play time as often as the Switch reports it to Nintendo, and polls once a
  minute. A Switch without internet only picks up limit and lock changes once it is back online; until then its last
  limit applies. Using the computer and the Switch at the same time counts twice. On a console with profiles of
  several children, KidCTL doesn't control the limit; there Switch time only counts on the computer (see
  [Nintendo Switch](nintendo.md)).
- **Server taken over:** anyone with full control of the server can read the families' data, change or lift rules, lock
  children out and send them messages. They are not meant to be able to dictate commands or install programs without our
  signature on the children's computers. They can, however, use the move feature to redirect the computers to another
  server permanently; this persists even after your own server is clean again. After such an incident, therefore pair
  all of the children's computers again.

## Linux

- **Desktops:** only KDE Plasma and GNOME on Wayland; no X11, no other desktops (Cinnamon and COSMIC
  are to follow).
- **Debian/Ubuntu, Fedora, openSUSE:** 64-bit PCs (amd64) only.
- **Blocking USB drives and phones:** KidCTL blocks phones and cameras by revoking the child's access to the device.
  This can take a few seconds; a file manager that opened the phone in the meantime is closed. Sticks that were
  mounted before blocking was switched on are unmounted (if busy: read-only).
- **GNOME lock screen (GNOME 50, e.g. Fedora 44):** GNOME unlocks the screen even though the sign-in lock rejects
  the login. This only lets the child back into the running session until KidCTL ends it after the warning; a new
  sign-in stays locked.
- **Fedora KDE (Plasma Login Manager):** the sign-in lock works, but the login screen only shows "Login failed"
  without KidCTL's hint.
- **openSUSE with GNOME:** the AppIndicator extension is missing from the standard repositories, so there is no tray
  icon; remaining time and chat via "KidCTL" in the app overview.
- **GNOME:** no automatic login (GDM autologin) for children – with the sign-in lock active the
  screen would stay black. The web interface reports such a setting under "Integrity".
- **Ubuntu:** "Files" (Nautilus) is always allowed because Ubuntu's desktop icons need it.
- **Snap and Flatpak:** allowing a Snap or Flatpak app allows everything inside its sandbox (including
  `snap run --shell` or `flatpak run --command`). Flatpak apps that the child installs just for themselves
  (`flatpak --user`) are not supported.
- **Updates:** on Linux the agent doesn't update itself but comes with the normal system updates
  (pacman, apt, dnf or zypper).
- **Widgets and extensions:** Plasma widgets and GNOME extensions that the child installs themselves run
  inside the desktop shell and are not program starts. They don't get around the time limit, web filter or
  sign-out.
- **Shell commands:** commands such as `sh -c …` (e.g. via KRunner) are allowed because parts of the system need them.
  They can only start allowed programs, though: the child's own programs and scripts from their
  home folder don't run.
- **System scripts:** shell scripts from `/usr`, `/etc` and `/opt` are always allowed (the program they start is
  checked). Applications that consist only of a shell script under `/usr` therefore can't be
  blocked.
- **Helper programs:** programs that an allowed app calls internally (e.g. `git` from Kate) are blocked
  until they are allowed themselves.
- **Web filter:** programs that ask systemd's name resolution directly (e.g. `resolvectl`) bypass
  it; browsers and normal programs don't. If the firewall configuration is reloaded or removed, the
  filter can be open for up to 60 seconds until KidCTL restores it.

- **Tooltip on GNOME:** the AppIndicator extension shows no tooltip on hover. The remaining time is shown at the
  top of the icon's menu; warnings and the countdown work as before.
- **Lutris and Bottles:** KidCTL detects Windows games (Wine) started by Lutris and programs from a bottle's
  program list (see [Games](games.md#lutris-and-bottles)). Not detected are Linux games from Lutris and programs
  that run in Bottles only via "Run executable…" without an entry in the program list – they don't count towards
  game time or the game limit. As a workaround, use the "Counts as a game" switch in the program list, if the game
  appears there.
## Windows

- **x64 only:** no Windows on ARM.
- **Blocking USB drives:** Windows can only block drives for all devices at once. If a foreign drive is plugged in
  next to an allowed one, the allowed one is blocked for the child too. Phones can't be allowed individually on
  Windows. Windows only applies a changed lock when a device arrives. KidCTL therefore briefly restarts plugged-in
  drives: open windows on them close and running copies are aborted. USB 3 drives that Windows attaches as SCSI
  devices (UAS) may need to be plugged in again.
- **Sign-in screen:** for the sign-in lock, KidCTL disables the account. Windows then hides it on the
  sign-in screen (via "Other user" only "account disabled" appears); there is no custom
  notice.
- **Web filter for the whole computer:** the filter of the child who is currently signed in at the front applies – also
  to services, background programs and users signed in in the background, e.g. a parent who
  stays signed in via "Switch user", and their company VPN.
- **Windows services are always allowed:** in allow-list mode, Windows Update, Defender, SmartScreen,
  time synchronisation, certificates, licences and the connectivity test stay reachable. Known background noise
  (telemetry, widgets, weather, Edge configuration) stays blocked and doesn't appear in the log. Bing is the
  default search in Edge and stays visible so that the child can ask for access.
- **Open connections:** after a user switch, blocking only applies to new connections; a running
  download of a child continues until it finishes. After a network adapter is added (e.g. VPN),
  Windows can use its DNS servers for up to 30 seconds.
- **Foreign DNS service:** at startup KidCTL stops any running `unbound.exe`, including one that doesn't belong to
  KidCTL.
- **Very short programs:** app control continuously checks started programs. Very short-lived programs
  (e.g. `reg.exe` from `cmd /c`) can slip through; the child's own programs still don't run because of the
  execution ban. `cmd /c …` is allowed because Windows components need it – what it starts is checked.
- **Allowed apps in the profile:** the child can put their own libraries (DLLs) into the folder of an allowed app
  in the user profile – as with Steam.
- **Installing on their own:** with app control active the child can't install anything (installer in the
  Downloads folder). Programs that Windows already blocks at startup show no notification and no "Ask for
  access" – the parents allow them in the web interface or briefly switch to "Off" for installing.
- **Other writable folders** (e.g. under `C:\ProgramData`) have no execution ban: programs in them that
  belong to the child are blocked, libraries (DLLs) from them are not.
- **Folders of released launchers:** if a launcher is released, programs in its game folders and (Battle.net) in
  `C:\ProgramData\Battle.net` run too – even if they belong to the child. These folders are writable for all users;
  a child could put its own programs there and start them.
- **Minecraft Launcher:** if it is released, programs named `java.exe`/`javaw.exe` in its package data in the child's
  profile (`AppData\Local\Packages\Microsoft.4297127D64EC6_…\LocalCache`) run – even if they belong to the child.
  The folder is writable for the child.
- **Store apps:** the built-in Microsoft apps show names from a fixed list; other Store apps the
  name from the app package.
- **Full-screen games:** warning windows don't appear over games in exclusive full screen; sign-out still
  happens.
- **Games without a launcher:** a game that is started directly via its `.exe`, without a launcher and without a
  known manifest, only counts as a game if "Counts as a game" is switched on for it in the program list.
- **Wargaming:** KidCTL only detects its games while the launcher starts them. The name
  comes from the `.exe`, and each `.exe` counts as a separate game.
- **Tray app:** a child could falsify the display of other users' tray apps. Enforcement by the
  KidCTL service is not affected.
- **No code signature:** SmartScreen asks on first installation, Defender may report false positives – see
  [Code signing](code-signing.md).
- **Languages:** web interface, emails, push and everything on the child's computer are available in German,
  English and Spanish. The project website, the guides in `docs/` and newsletter texts exist in German and
  English only – Spanish users see the English version. Public holidays are shown with English names in Spanish.
