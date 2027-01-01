# Settings in the web interface

When you add a child (*Children*), an **age preset** can set sensible starting values. You can change everything freely
afterwards; KidCTL does not store the age group, and existing children are not changed.

| Preset | Screen time (Mon–Fri / Sat+Sun) | of which games | Allowed from 8:00 until | Websites | AI |
|---|---|---|---|---|---|
| 6–9 | 30 / 60 min | 20 / 40 min | 19:00 | only Wikipedia, ANTON and Scratch | blocked |
| 10–12 | 60 / 90 min | 30 / 60 min | 20:00 | all except ads, malware, adult content, gambling | blocked |
| 13–15 | 90 / 150 min | 60 / 90 min | 21:00 / 22:00 | as 10–12 | websites allowed, programs 30 min |
| 16 and older | 150 / 240 min | no limit | 22:00 / 23:00 | as 10–12 | allowed |

SafeSearch is always on, app control always off. Without a preset, 60 min per day from 8:00 to 20:00 apply, with no
website filter and no limits. The values are suggestions by KidCTL, not a recommendation by an expert body.

Per child (the child's page):

- **Screen time**: weekly schedule with daily allowance and allowed hours (weekdays and
  weekend, or each day separately). If "until" is earlier than "Allowed from" (e.g. 16:00 to 01:00), the allowed hours
  run past midnight (ending at 06:00 at the latest); time after midnight already counts towards the next day's allowance.
- **Blocked times**: up to three times per day (e.g. school 08:00–13:00, dinner 18:00–19:00) during which the computer
  is locked even if time is left – with a warning, just like at the end of the time. Optionally named; the child sees
  the name in the tray app. Extra time does not lift blocked times. The section is collapsed as long as no blocked time
  is set.

  > [!NOTE]
  > Blocked times and hours past midnight need KidCTL 0.47 or later on the child's computer. Older versions only
  > enforce the allowed hours up to 23:59; the "Times" page lists such computers.
- **Game limit** ("of which games" in the weekly schedule): at most this many minutes of games per day
  (Steam, Heroic, Lutris, Bottles and apps in the "Games" group, not the launchers; see [Games](games.md)). Warnings 5 and 1 minute
  before, then games are closed; the rest of the computer stays usable. Empty = no limit.
  Further apps count as games if the "Game" box below the app is ticked in the app list
  (e.g. Roblox or the Minecraft launcher; apps in the "Games" group are always games). After saving, apps marked
  this way – including custom programs – are listed in the "Games" group.

  ![Weekly schedule with allowed hours and "of which games"](img/en/game-limit.webp)

- **Program limits** (child → *Times*): a separate daily limit in minutes for an app from the app list or a
  category – *Browser*, *Chat*, *Music & video* or *AI*; at most 20 limits per child, the same value every day. The limit
  applies within screen time: warnings 5 and 1 minute before, then the app is closed and closed again on every
  start until the end of the day; the rest of the computer stays usable. The *Today* tab shows how much of it has
  been used today, the tray app shows the child the time left.
  - Time counts while at least one matching app is open; several at once count once, summed over all of the child's
    computers. "Doesn't count" apps can be limited too.
  - KidCTL detects *Browser* by program name, even without an entry in the app list, and *Chat* and *Music & video*
    by the apps' category (estimated from the name on Windows).
  - *AI* covers known AI programs: ChatGPT, Claude, Copilot and Perplexity as well as local AI such as LM Studio, Jan,
    GPT4All, Alpaca and Ollama. AI websites in the browser do not count; you can block them under *Internet*.
  - With 0 minutes an app or category is blocked completely (in trust mode the child only gets notices).
  - Credits, the time bank and approved requests only add screen time, not time for a program limit – for more
    time the parents change the limit. Games are still limited by the game limit.

  > [!NOTE]
  > Program limits need KidCTL 0.48 or later on the child's computer; older versions don't enforce them. The
  > *AI* category needs version 0.54. The card lists such computers.

- **School holidays and public holidays**: enter school holiday periods once for the family under *Settings → Family →
  Holidays*; on those days each child's **school holiday schedule** applies (child → *Times*, same fields as the
  weekly schedule; until it is saved, the weekly schedule also applies during school holidays). There you also pick
  the **public holidays** (Germany, Austria, Switzerland with state or canton, or nationwide only): a public holiday
  counts as a selectable weekday (default Sunday), taken from the school holiday schedule during school holidays.
  The server calculates public holidays itself, without fetching anything from the internet. The *Times* tab shows
  the school holidays and public holidays of the next 14 days. No new agent is needed for this.
- **Time bank** (child → *Times*, off by default): a selectable share (25, 50 or 100 %) of the minutes not used on
  a day goes to the bank and is allowed in addition on the following days – at most the set amount per day
  (5–120 min), oldest balance first. Balance expires after 1–14 days, the bank holds at most three times the daily
  amount. Only the daily time of the weekly or school holiday schedule counts, not extra time; game limit, allowed
  hours and blocked times stay unchanged. Minutes are saved from the day after switching it on, switching it off
  deletes the balance. The *Today* tab shows how much is added today and how much is in the bank. A day's balance
  reaches a computer as soon as it is connected and then applies offline too until the end of the day; no new agent
  is needed for this.
- **Chores** (*Settings → Family → Chores*): create chores with a number of minutes and assign them to the children, per chore
  "at most N× per day" or "once", optionally "also counts for games". The child reports via *Chore done …* in the
  tray menu, you confirm in the chat (minutes adjustable) or reject. The credit applies to today, after today's
  allowed time has ended to tomorrow. Open and confirmed reports count towards "N× per day", rejected ones don't;
  open reports expire after 7 days. Under child → *Times* you can set a daily cap. The child's computer needs kidCTL
  0.50 or newer.
- **Trust mode** (child → *Times*): for older children. When screen time, game time or a program limit is used up,
  there is no sign-out and nothing is closed: the child gets notices (beforehand as usual, then every 15 min), you get
  a push notification when the limit is exceeded and once more after one hour. *Today* and the overview show the
  overtime. Allowed hours, blocked times and "Lock now" still apply. Optionally an emergency stop applies: after that
  many minutes of overtime the child is signed out or the program is closed after all. Overtime is not deducted from
  the next day. The child's computer needs kidCTL 0.50 or newer, older versions still sign out.
- **Family pause** (overview, from two children on): locks all children at once – for 30 minutes, 1 hour or until you
  unlock, after a warning time (default 1 minute, 0 = immediately). A set duration also runs out without an internet
  connection; "End pause" only reaches computers that are currently connected.
  - With the box to keep "Doesn't count" programs allowed ticked, the child stays signed in: everything except their
    "Doesn't count" apps (see below) is closed, even without app control. Browsers are never included, so learning
    websites don't work during the pause. Screen time stands still meanwhile; allowed hours, blocked times and a
    used-up allowance still apply.
  - Children without such apps are locked completely. With app control set to "Block", an app must also be
    allowed.
  - Individual locks stay untouched: a child locked with "Lock now" stays locked completely, even when the pause
    ends. "Unlock" for one child lifts both, only for that child.
  - A Nintendo Switch is only paused too if KidCTL controls it (see [Nintendo Switch](nintendo.md)).

  > [!NOTE]
  > Allowed apps during the family pause need KidCTL 0.54 or later on the child's computer; older versions lock
  > completely. The card lists such computers.
- **Add time**: extra minutes, longer allowed hours or extra game time for
  a specific date. Extension and game time requests from the tray app can also be approved directly
  in the chat.
- **Apps**:
  - **Off**
  - **Monitor only**: recommended to start with, to see what is being used. Blocks nothing,
    apps in the home folder start too. Exception on Linux: nothing starts from `/tmp`, `/var/tmp`
    and `/dev/shm` on the whole computer, regardless of the mode.
  - **Block**: only allowed apps. The catalogue fills with what the computer
    reports. Steam can only be allowed as a whole.

  ![App control in "Block" mode with the catalogue by group](img/en/programs.webp)

- **Doesn't count** (app list, box below the app): learning apps, office and the like use no screen time as long as
  no other app from the list and no game is open besides them. An empty desktop counts as before, and so does any
  open browser. Allowed hours and blocked times still apply; once screen time is used up, the session ends as usual.
  The apps still appear in the statistics, and the tray app shows the child "Your time is not running right now".
  - Browsers, terminals, file managers, development tools, game launchers and games cannot be exempted – the
    child's computer checks this itself as well.
  - Apps running in the background (e.g. update notifier, cloud sync) count as open; mark them as "Doesn't count"
    too if needed.
  - On Windows only for apps under "Program Files" and Store apps, not for apps in the user folder.

  > [!NOTE]
  > "Doesn't count" needs KidCTL 0.48 or later on the child's computer; older versions keep counting every minute.
  > The "Apps" page lists such computers.

- **USB drives** (page "Programs", card at the bottom): blocks USB sticks, external hard drives, memory cards,
  CD/DVD, disk images (ISO) and phones for the child. New children are blocked; for children from before the update,
  blocking is off until you switch it on. Keyboard, mouse, headset and controller are never affected.
  - If the child plugs in a blocked drive, they get a notice with *Ask for access*; you allow or reject it in the
    chat. *Settings → Family → Drives* lists all drives seen; there you allow or revoke them for the whole family. A drive is
    recognised by its serial number.
  - On allowed drives only files can be used, programs stay blocked. A Steam library on an allowed drive keeps
    working through Steam.
  - Blocking works independently of app control. Without "Block", programs can still be downloaded from the
    internet; the limits are listed under [Limitations and known gaps](limitations.md).

  > [!NOTE]
  > Blocking USB drives needs KidCTL 0.50 or newer on the child's computer. The "Programs" page names computers
  > with older versions.

- **Internet** (web filter):
  - **Off**
  - **Allow list**: only what is allowed. There are bundles such as YouTube, Wikipedia, learning apps,
    Microsoft 365 or AI chatbots (only assistants such as ChatGPT, no companion bots such as Character.AI).
  - **Block list**: block lists, e.g. HaGeZi Multi + NSFW, plus your own blocks and exceptions.
    - **AI chatbots** (under "Blocked services", off by default) blocks ChatGPT, Gemini, Claude, Copilot, Perplexity,
      Grok, DeepSeek, Meta AI, Mistral, Poe, Duck.ai, Kimi, Qwen, Character.AI, Replika, JanitorAI and Chai.
    - To allow a single service anyway, add its address to the exceptions, e.g. `chatgpt.com`. What remains available is
      listed under [Limitations](limitations.md#everywhere).
  - SafeSearch per child.
  - Your own allowed or blocked domains: at most 1,000 per field.

  ![Web filter with allowed services and custom domains](img/en/web-filter.webp)

- **Statistics**: usage over the last 14 days and time per app.
- **Access requests**: when an app is blocked, the notification on the child's computer has the button
  "Ask for access". The child requests blocked websites via the tray menu "Blocked – ask for
  access …". The request appears in the chat (with push) with **Always allow**, **Today only**
  (valid until midnight) or **Decline**. Permanent approvals then appear in the app or
  website list and can be withdrawn there.

  ![Chat with an access request and a game time request](img/en/access-request.webp)

Per device: alert when the device has been offline for more than X hours (default 48 h). If a newer kidCTL version is
available, start the update with the **Update** button on the device page ([Updates](updates.md#update-via-button)).

## Notifications

Under *Settings → Notifications* each parent sets up for themselves:

- **Push notifications** per device or browser, with a test. They contain the full text (end-to-end encrypted).
- **Additional channels**: up to five channels via ntfy, Matrix or your own webhook, each with a choice of event groups
  (requests and messages, alarms, account and operation), test message and status. They only carry the type of event
  and a link, no names. Setup: [Notifications](notifications.md).
- **Usage report by email** weekly or monthly.

## Signing in and passkeys

Signing in takes two steps: first email address and password, then the code from the authenticator app. A **passkey**
is more convenient: you sign in with your fingerprint, face or device PIN, without password and code. The email field
suggests saved passkeys, or use the "Sign in with a passkey" button.

- **Create:** Profile → "Passkeys". First you briefly confirm that it is you: with password and code or with an existing
  passkey. The confirmation lasts 5 minutes. Then enter a name and tap "Add passkey". This way you create one on your
  phone and one on your computer. Passkeys from iCloud or Google are marked as "synced".
- **Deleting** and changing your password or authenticator require the same fresh confirmation. Every new or deleted
  passkey triggers a notification email.
- **Recovery:** "Forgot password" and resetting the authenticator remove all passkeys of the account. They have to be
  created again afterwards. "Sign out all sessions" keeps passkeys.
- Password and authenticator always remain available for signing in, also without JavaScript.

> [!NOTE]
> Passkeys are bound to the server's address (e.g. `kids.example.org`). If the server moves to another domain, all
> passkeys have to be created again.

## Language

KidCTL speaks English, German and Spanish. Parents choose the language in their profile (default: browser
language). On the child's computer, the language of the child's desktop session applies (Plasma: System Settings →
Region & Language; GNOME: Settings → System → Region & Language); before sign-in on GNOME
the language chosen there, otherwise the system language from `/etc/locale.conf`. Everything that starts with
`de` results in German, `es` (also `es-AR`, `es-MX`, `es-419`) in Spanish; everything else in English.

## Suggest a feature

Settings → About → "Suggest a feature" (in hosted operation also on the *Support* page): title (at most 120 characters),
category, description (at most 5000 characters) and optionally how important the wish is to you. The suggestion is
sent by email to the development team. Your email address is only included if you tick "Follow-up questions allowed";
this needs a confirmed address in your profile. Each parent can send up to 5 suggestions a day.

> [!NOTE]
> When self-hosting, the feature is off until `FEATURE_REQUEST_EMAIL` is set
> ([Server](server.md#configuration-env)). Without it, no suggestion leaves the server.
