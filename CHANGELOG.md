# Changelog

All changes to kidCTL that parents and self-hosters can see, newest version first. Areas: **Server** (server and
parent web UI), **Linux** and **Windows** (agent on the child's computer), **Tray** (the child's app). Security fixes
only appear here once the corresponding security advisory has been published.

## Unreleased

### Features

- **Server:** Family pause on the overview: lock all children at once – 30 minutes, 1 hour or until you unlock;
  individual locks are not affected.
- **Linux:** “Doesn't count” apps can stay allowed during the family pause: the child stays signed in, everything
  else is closed, screen time stands still (agent 0.54 or later, older ones lock completely).
- **Windows:** “Doesn't count” apps can stay allowed during the family pause, as on Linux.
- **Tray:** Shows the running family pause and when it ends.
- **Server:** AI chatbots (ChatGPT, Gemini, Claude, Copilot, Character.AI and more) can be blocked all at once in the web
  filter or – without companion bots – allowed; AI programs appear in the "AI" group of the app list.
- **Server:** Age presets when adding a child (6–9, 10–12, 13–15, 16 and older): starting values for screen time, allowed
  hours, game limit, web filter and AI, freely adjustable afterwards; without a preset the previous values apply.
- **Linux:** Limit for the new "AI" category (ChatGPT, Claude, LM Studio and more); 0 minutes = blocked.
- **Windows:** Limit for the new "AI" category (ChatGPT, Claude, Copilot and more); 0 minutes = blocked.

### Fixes

- **Server:** Stays reachable after a restart when many devices reconnect at the same time.
- **Linux:** Reconnects at staggered times within a minute after a server restart.
- **Windows:** Reconnects at staggered times within a minute after a server restart, as on Linux.
- **Linux:** The web filter also starts when its previous port is in use on the device (child without internet).
- **Server:** Clearing the chat and simultaneous approvals no longer bypass the daily cap for chores.
- **Server:** USB drives allowed in the chat take effect immediately on all of the family's devices.
- **Server:** Family import accepts larger exports; if an export is too large for it, you are told before the download.
- **Server:** Nintendo Switch: no more brief network error after a change; several families are polled at the same time.
- **Server:** A newsletter continues to be sent after a server restart instead of staying on "sending".
- **Server:** The server log no longer contains full email addresses or subject lines.

## 0.53.3 – 2027-01-01

### Fixes

- **Security:** **Linux**/**Windows:** A child could delay the enforcement of limits and, on Linux, the counting of time
  ([GHSA-8243-9hqj-rprm](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-8243-9hqj-rprm)).
- **Security:** **Server:** Target addresses of push subscriptions were not checked
  ([GHSA-gm7m-h3wg-m7p8](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-gm7m-h3wg-m7p8)).
- **Server:** Push notifications: at most 10 devices per parent; the eleventh replaces the oldest.

## 0.53.2 – 2026-12-31

### Fixes

- **Security:** **Linux:** One-click update on Arch Linux accepted older signed versions
  ([GHSA-222q-h344-ffmh](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-222q-h344-ffmh)).
- **Security:** **Linux:** Restrictions could be applied to system accounts
  ([GHSA-g6pj-r5f6-jprc](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-g6pj-r5f6-jprc)).
- **Security:** **Linux:** Unvalidated serial numbers in the USB block list
  ([GHSA-9v42-qmvf-gfjm](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9v42-qmvf-gfjm)).
- **Server:** Updated dependencies (Dependabot).

## 0.53.1 – 2026-12-15

### Features

- **Server:** Spanish as a third language: “Español” in the profile and in the language switch, web interface,
  emails and push in Spanish; missing texts fall back to English.
- **Linux:** Agent, tray app and login lock screen in Spanish when the child's desktop session is Spanish
  (also regional variants such as `es-AR` or `es-419`).
- **Windows:** Agent and tray app in Spanish when Windows runs in Spanish.

### Fixes

- **Windows:** Agent notifications (time left, lock, messages, “Request more time” button) appear in the child's
  language instead of always in German.
- **Linux:** The “Request more time” button in time-left warnings appears in the child's language instead of always
  in German.

## 0.53.0 – 2026-12-10

### Features

- **Server:** Prebuilt server image for `linux/amd64` and `linux/arm64` with every release (`ghcr.io/adriannoss/kidctl`),
  including the signed packages for all child computers (pacman, APT, RPM, Windows installer): your own server serves
  them, a build computer is no longer needed. Include it via `docker-compose.image.yml`, update with `docker compose
  pull` and `up -d`, verify its origin with `gh attestation verify`. Thanks to Catriel Müller.

## 0.52.1 – 2026-12-09

### Fixes

- **Server:** The Docker image now applies current Debian security updates at build time (e.g. OpenSSL), even before the Python base image includes them.
- **Server:** Pages with oversized numbers in the address (e.g. `/children/99999999999999999999`) now answer “Not found” instead of a server error.
- **Server:** The Docker image no longer contains pip (not needed at runtime), and all responses carry the protective header `X-Content-Type-Options: nosniff`.

## 0.52.0 – 2026-12-07

### Features

- **Server:** Notifications additionally via ntfy, Matrix or a custom webhook, per parent under
  *Settings → Notifications*.
- **Server:** Public changelog on the project site; the *About* tab and the “New in version …” notice link to
  “All changes”.
- **Linux:** Children's computers with Fedora 44/45 (KDE, Workstation) and openSUSE Tumbleweed/Leap 16 (new –
  feedback welcome): RPM packages from your own signed repository, SELinux stays in enforcing mode.

### Fixes

- **Linux:** Removing kidctl no longer leaves `/var/tmp` without execute permission when the package manager is
  using it.

## 0.51.0 – 2026-12-06

Version 0.50 was not released separately; its changes are included here.

### Features

- **Server:** Chores: parents create chores, confirm finished ones and add time for them, with a cap and expiry.
- **Tray:** The child reports finished chores in the tray app and is notified when they are confirmed.
- **Server:** Trust mode per child: quota and limits only warn instead of logging out; parents get a push
  notification, an emergency brake remains.
- **Server:** Block USB drives per child; allowed devices per family, requests from the child via chat.
- **Linux:** USB mass storage is blocked for restricted children; allowed devices for files only.
- **Windows:** USB mass storage is blocked for restricted children, with a notice and “Request access”.
- **Server:** Nintendo Switch (experimental): Switch time counts towards the quota, the games limit and the time
  bank; if you like, kidCTL sets the console's limit and lock.
- **Server:** Settings are split into tabs: Family, Notifications, Account & data, About.
- **Server:** Links to support the project (GitHub Sponsors, Ko-fi) in the web UI and selected emails; can be turned
  off with `KIDCTL_SUPPORT_LINKS`.

### Fixes

- **Linux:** No false alarm from the integrity check while the GNOME screen is locked.
- **Tray:** On Windows, disabled primary buttons are grey.
- **Server:** Status labels (pills) are vertically centred.
- **Server:** Updated dependencies (Dependabot).

## 0.49.0 – 2026-11-30

### Features

- **Server:** Nintendo Switch (experimental, display only): the Switch's play time, games and remaining time under
  “Today” and in the statistics; the consoles appear in the device overview.
- **Server:** “Suggest a feature”: parents send ideas for new features right from the web UI.

### Fixes

- **Server:** Nintendo setup: “Generate new link” button when the login link has already been used.
- **Server:** Nintendo: newer library, because Nintendo rejected the old app identifier.
- **Server:** Nintendo: “New play time last” and “Fetched” instead of an outdated “As of”.

## 0.48.0 – 2026-11-26

### Features

- **Server:** Limit per app or category (browser, chat, music & video), up to 20 per child, counted across all
  devices (agent 0.48 or later).
- **Server:** “Doesn't count”: selected learning and office apps don't use up screen time (agent 0.48 or later).
- **Server:** Time bank: part of the unused minutes can be carried over to the following days.
- **Linux:** Apps on USB sticks and external drives can't be allowed.
- **Windows:** Apps on USB sticks and external drives can't be allowed.
- **Server:** “Pair device” links the latest Windows installer directly; blocked times can be collapsed; custom
  domain lists hold up to 1,000 entries.

### Fixes

- **Server:** `cli master-key` and `cli vapid-keys` also run with an incomplete `.env`.
- **Server:** Save buttons in the settings are aligned consistently.

## 0.47.0 – 2026-11-23

### Features

- **Server:** School and public holidays: holiday periods per family, a holiday schedule per child, public holidays
  for Germany, Austria and Switzerland without external requests.
- **Server:** Up to three blocked times per day and allowed time past midnight until 06:00 (agent 0.47 or later,
  protocol 2).
- **Linux:** Games from Lutris and Bottles are recognised by their names.
- **Tray:** Notice when the server drops a message because of too many messages in a short time.

## 0.46.1 – 2026-11-23

### Fixes

- **Linux:** `noexec` on home and game folders only applies in “Block” mode; in “Monitor only” mode, programs from
  there start again.
- **Server:** Updated dependencies (Dependabot).

## 0.46.0 – 2026-11-22

### Features

- **Server:** Update button on the device page (each computer has to be brought to 0.46 by hand once).
- **Linux:** The agent installs updates on request, only kidCTL packages from the signed source.
- **Windows:** The agent installs updates on request, only signed kidCTL installers.
- **Server:** About section with version, release date and links; notice about newer versions (`UPDATE_CHECK`).
- **Server:** After an update, the overview shows once what is new.
- **Tray:** “About” menu entry with the installed version.

## 0.45.2 – 2026-11-22

### Features

- **Server:** A child's app list shows tiles, games are grouped under “Games”.
- **Tray:** On Windows, windows and dialogs show the KidCTL icon in the title bar and taskbar.

### Fixes

- **Security:** **Linux:** With SafeSearch enabled, a blocked domain could be reachable
  ([GHSA-6gh6-9rhc-2x2w](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-6gh6-9rhc-2x2w)).
- **Windows:** Custom blocks also apply to names that SafeSearch rewrites.
- **Server:** The buttons of the invoice view are aligned properly.

## 0.45.1 – 2026-11-22

### Features

- **Server:** Devices can be removed in the parent web UI.

### Fixes

- **Linux:** No flood of notifications with the whole chat history after a new assignment; decisions made while
  offline are applied during sync.
- **Windows:** No flood of notifications with the whole chat history after a new assignment; decisions made while
  offline are applied during sync.
- **Windows:** Games from Battle.net, EA app and Ubisoft Connect start without extra block dialogs when the launcher
  is allowed.
- **Windows:** Ubisoft games are recognised; launcher entries don't count as games.
- **Windows:** Minecraft: Gaming Services and GameInput are part of the base set, the Java Edition counts as a game.

## 0.45.0 – 2026-11-21

### Features

- **Server:** Newly issued invoices show the service's logo and name from the branding settings.
- **Server:** Python packages and the base image are only installed with hash verification.

### Fixes

- **Linux:** Connection to `https://` servers with newer `python-websockets` (14 or later) repaired.
- **Linux:** Tray app connections that stop responding are closed immediately.
- **Server:** `docker-compose.yml` permanently redirects `http://` to `https://`.

## 0.44.2 – 2026-11-21

### Fixes

- **Server:** Additional protective headers on every response, including `Permissions-Policy`.

## 0.44.1 – 2026-11-20

### Fixes

- **Security:** **Linux/Windows:** A local tray connection could stop enforcement
  ([GHSA-8rhw-3w88-c4q5](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-8rhw-3w88-c4q5)).
- **Security:** **Linux/Windows:** Missing rate limit for messages from the child
  ([GHSA-9jpp-3jrg-6832](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9jpp-3jrg-6832)).
- **Security:** **Linux/Windows:** Server relocation to an unencrypted address
  ([GHSA-pc77-rv46-jjjp](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-pc77-rv46-jjjp)).
- **Security:** **Server:** Authenticator attempt limit with concurrent requests
  ([GHSA-9j39-9rgp-64qj](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-9j39-9rgp-64qj)).
- **Security:** **Server:** Pairing code redeemable more than once with concurrent use
  ([GHSA-cxr8-m76j-x35w](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-cxr8-m76j-x35w)).
- **Security:** **Server:** Client address taken from untrusted proxy headers; new setting `TRUSTED_PROXIES`
  ([GHSA-j2pc-62p2-gg7j](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-j2pc-62p2-gg7j)).
- **Security:** **Server:** Payment webhook parsed data before authentication
  ([GHSA-5cv2-m8xm-h356](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-5cv2-m8xm-h356)).
- **Security:** **Server:** Resource consumption during family import
  ([GHSA-mj6x-2wj9-rfx2](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-mj6x-2wj9-rfx2)).
- **Security:** **Server:** Concurrent actions on the same invoice
  ([GHSA-p67g-62fj-w22c](https://github.com/AdrianNoss/kidCTL/security/advisories/GHSA-p67g-62fj-w22c)).
- **Linux/Windows:** Damaged state files no longer prevent the agent from starting.
- **Server:** Agent messages are processed in the background, usage is recorded with a single query.
- **Server:** Versioned static files are cached by the browser for a long time.

## 0.44.0 – 2026-11-20

### Features

- **Server:** Stricter Content Security Policy: injected styles are blocked (no `unsafe-inline`).

### Fixes

- **Server:** The remaining time on the overview no longer wraps; “Recently blocked” is complete on phones.
- **Server:** The “Screen time per day” chart fits narrow screens.
- **Server:** No confusing browser message when the passkey suggestion is unavailable.
- **Server:** Consistent spacing for buttons and select fields.

## 0.43.0 – 2026-11-20

### Features

- **Server:** Sign-in with a passkey for parents and operators; notification email for every new or deleted passkey.

## 0.42.0 – 2026-11-20

Versions 0.39.0 to 0.41.0 were not tagged separately; their changes are included here.

### Features

- **Tray:** On Linux, a tray icon like on Windows: KidCTL icon with a coloured status dot, matching a light or dark
  panel.
- **Server:** The admin area uses the navigation of the parent interface.
- **Server:** Invitation codes can be sent and resent by email.
- **Server:** Link to the operator's homepage below the sign-in.
- **Server:** Sign-in in two steps: password first, then the code from the authenticator app.

## 0.38.0 – 2026-11-19

### Features

- **Tray:** On Windows in the Windows 11 style: light or dark mode, accent colour, tray icon with status dot,
  notifications with logo.
- **Windows:** Tidier installer, server address and pairing code are stacked.

## 0.37.0 – 2026-11-19

### Features

- **Server:** Consistent HTML emails with logo, light and dark mode, plain-text version and a footer with the reason
  and provider details.
- **Server:** Admin area: preview and test send for every email type; newsletter in Markdown with preview.

## 0.36.0 – 2026-11-19

### Features

- **Windows:** Games from EA app, GOG Galaxy and Battle.net are recognised; games started by launchers count even
  without prior detection.

### Fixes

- **Windows:** Games newly installed via Steam count as games after a few seconds instead of hours.

## 0.35.0 – 2026-11-18

### Features

- **Server:** Custom branding (white label): name, logo and app icon, with “powered by KidCTL”.
- **Server:** Newsletter with consent per family (hosted operation).
- **Server:** Admin area: family search with advanced filters; own profile for operators with password,
  authenticator and sessions.

### Fixes

- **Server:** The bottom bar of the PWA shows the “Support” entry in full.
- **Server:** Admin area: spacing and alignment in the family and invoice views corrected.

## 0.34.1 – 2026-11-18

### Fixes

- **Security:** **Server:** The language switcher could redirect to external websites (affected 0.26.0–0.34.0;
  [news](https://kidctl.de/news/2026-11-18-version-0-34-1/)).

## 0.34.0 – 2026-11-18

### Features

- **Server:** Additional parents via invitation link instead of an account with a preset password.
- **Server:** Family name; export of all of a family's data as ZIP and import into an empty family.
- **Server:** Admin area `/admin` for operators of several families: roles, log, overview with search and filters,
  detail view.
- **Server:** Sign-up of new families (`REGISTRATION=open|invite|closed`) with invitation codes, trial period and
  subscription groundwork.
- **Server:** Support access (read-only, time-limited, logged) and support tickets.
- **Server:** Invoices with cancellation and archive.

### Fixes

- **Server:** Updated dependencies (Dependabot).

## 0.33.0 – 2026-11-17

### Features

- **Server:** PostgreSQL with migrations; one-time import from SQLite (`cli import-sqlite`), backup via `pg_dump`.
- **Server:** Operating mode `KIDCTL_MODE=single|saas` with families; sign-in by email with confirmation.
- **Server:** Names, chat, log, statistics and email addresses are encrypted with a key per family
  (`KIDCTL_MASTER_KEY`).
- **Server:** Delete a family by discarding its key, retention periods, clear chat.
- **Server:** Web UI and report email in Material 3 style, built for phones, light and dark.
- **Server:** `/.well-known/security.txt`.
- **Tray:** At the first sign-in, the tray app shows once what kidCTL records and what it doesn't.
- **Linux/Windows:** Pause mode (“KidCTL paused”) and automatic switch when the server moves.

### Fixes

- **Server:** The tooltip of the daily bars in the statistics is no longer cut off.

## 0.32.7 – 2026-11-10

Also includes the untagged versions 0.32.1 to 0.32.6.

### Features

- **Server:** A child's page is split into tabs: Today, Times, Internet, Apps, Statistics, Log, Chat.
- **Server:** The pairing page shows the steps for Windows and Linux.
- **Server:** License AGPL-3.0-or-later; “Source code” link in the footer (`SOURCE_URL`).
- **Server:** `/repo/` lists the Windows installers for download.
- **Server:** Steam is a single app for Linux and Windows.

### Fixes

- **Windows:** The agent no longer crashes in safe mode.
- **Server:** Findings of a security review of the whole system fixed.
- **Windows:** Pairing on fresh computers failed because of missing root certificates.
- **Windows:** The “Settings” app is part of the base set and is no longer closed.
- **Windows:** The execution ban in the user profile only applies in “Block” mode.

## 0.1–0.32: early development

October to early November 2026, without tags.

- **Server:** Own server with the parent web UI as a PWA, mandatory authenticator, push notifications and usage
  report by email.
- **Linux:** Agent for Arch Linux with KDE Plasma (Wayland): daily quota and time windows per weekday, warnings,
  logout and login lock, also offline.
- **Linux:** App whitelist, website filter via DNS with ready-made bundles, updates from a signed pacman
  repository.
- **Tray:** Remaining time, chat with the parents, requests for more time and for access.
- **Server:** Games limit per weekday and play time per game in the statistics.
- **Linux:** GNOME, Debian 13 and Ubuntu 24.04/26.04 with a signed APT repository.
- **Server:** German and English for the web UI, emails, push and everything the child sees.
- **Windows:** Windows 10 and 11 with screen time, app control, website filter, games limit and tray app; installer
  from your own server, self-update with signature check.
