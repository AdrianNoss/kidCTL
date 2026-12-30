# Nintendo Switch (experimental)

KidCTL shows a Nintendo Switch's play time for the child: in the "Today" tab and in the statistics. This covers
today's play time per profile and the games played, plus the console's limit and remaining time. Switch time counts
towards the child's allowance, and if you like, KidCTL sets the Switch's daily limit.

> [!WARNING]
> Experimental. Nintendo offers no official interface. KidCTL uses the same cloud interface as the
> "Nintendo Switch Parental Controls" app, through the library
> [pynintendoparental](https://github.com/pantherale0/pynintendoparental). Home Assistant uses it too. If
> Nintendo changes something, the display can stop working without warning.

## What KidCTL shows and what it doesn't

- **Switch time counts.** Today's play time of all profiles assigned to a child counts towards its allowance (with
  credits and time bank) and, if set, towards the games limit. On the computer, in the tray app ("of which Nintendo
  Switch") and in the "Today" tab, the remaining time is reduced accordingly. The screen time statistics still only
  show the computer; the Switch has its own card. If the child uses the computer and the Switch at the same time,
  the time counts twice, because Nintendo only provides totals.
- **Limit and remaining time apply per console.** Nintendo has no limit per profile. KidCTL shows the play time and
  games per player profile.
- **As current as the Switch.** The values come from the Nintendo cloud. If the Switch is offline, the last state
  stays. In the "Today" tab, "Last new play time" shows when new minutes last
  arrived, "Fetched" the last poll at Nintendo. The remaining time includes bedtime and can therefore drop without
  anyone playing.
- KidCTL polls once a minute. The statistics keep the play time per day for 13 months, like screen time (see
  [Data retention](retention.md)).

## Setup

Requirement: the Switch is linked to your Nintendo Account in the "Nintendo Switch Parental Controls" app.

1. In KidCTL choose **Settings → Family → Nintendo Switch → Set up connection**.
2. Open **Sign in with Nintendo**, preferably on a computer. On a phone with the Nintendo app, the app intercepts
   the next step.
3. Sign in with the Nintendo Account you use to manage the Switch in the app.
4. On the page "Linking an External Account", right-click **"Select this person"** and choose
   **"Copy link address"**. Do not click the button itself.
5. Paste the copied link into KidCTL and choose **Connect**. It starts with `npf54789befb391a838://auth`.

The sign-in link is valid for 30 minutes and only once. If it fails, choose **Generate new link** below the input field and start over.

After about a minute, *Settings → Family* lists the consoles with their player profiles. Assign each profile to a child.
Profiles without an assignment (e.g. your own) stay in the list but don't appear for any child. The consoles also show up in the device overview
(profiles, today's play time, last seen).

## Let KidCTL control play time

Under *Settings → Family → Nintendo Switch*, each console has the switch **Let KidCTL control play time** (default:
off). It can only be turned on if all assigned profiles of the console belong to exactly one child.

- When it is on, KidCTL sets the Switch timer to "daily" after every poll and the daily limit to *played on the
  console today + the child's remaining time*. The remaining time is the smaller of the allowance and the games
  limit, with credits, time bank and chore time.
- **Locked** (also by the family pause) or **outside the time window** (including blocked times): remaining time 0, the Switch reaches its
  limit. When unlocked or when the window starts, KidCTL releases the time again. This takes up to one poll
  interval.
- **Behaviour at the limit** follows the child's mode: normally "suspend software", in trust mode only a notice on
  the Switch.
- Nintendo doesn't accept limits above 6 hours; if the remaining time is larger, KidCTL sets "no limit".
- KidCTL only writes when something changes. While the switch is on, KidCTL overwrites changes made in the Nintendo
  app. KidCTL never touches bedtime, PIN or content restrictions.
- When you turn it on, KidCTL saves the limit, timer mode and behaviour at the limit. When you turn it off or
  **Disconnect**, it restores them. If that fails on disconnect (Nintendo unreachable), the connection stays until
  you try again.
- **Shared consoles** (profiles of several children) show "shared – limit is not controlled". There, Switch time
  only counts on the computer. If a new assignment makes a controlled console shared, KidCTL turns the switch off and
  restores the settings.
- While extra time from the Nintendo app is running, Nintendo doesn't allow any change; KidCTL shows this as a write
  error at the console and tries again after the extra time.

## Security and data

- KidCTL only stores the Nintendo sign-in (session token), never your password. The token grants full access to
  your Nintendo Account. It is stored in the database, encrypted with your family's key. It is not part of the
  family export and never appears in a log.
- **Disconnect** deletes the token, the consoles and the assignments. Past play time stays in the statistics. You
  can also revoke the access in your Nintendo Account.
- After moving to another server (export/import), set up the connection again.

## If something is wrong

| Display | Meaning |
|---|---|
| "sign in again" | Nintendo rejects the sign-in (password changed, access revoked). KidCTL stops polling until you sign in again under *Settings → Family*. |
| "Error" with a code | Nintendo was unreachable or reported an error. KidCTL retries automatically, with growing intervals up to 15 minutes. The last known values are shown. |
| "Error (update_required)" | Nintendo expects a newer app version. Only a KidCTL update with a newer library fixes this. |
| Console "outdated" | The last update of this console failed. The values are from the last successful update. |
| "Write error" (device overview) | KidCTL couldn't set the Switch's limit, e.g. because of extra time from the Nintendo app or because Nintendo was unreachable. The text is shown at the console under *Settings → Family*. KidCTL tries again at the next poll. |

## For self-hosters

| Variable | Meaning |
|---|---|
| `KIDCTL_NINTENDO` | `1`/`0`. Default: on in single-family mode, off with `KIDCTL_MODE=saas` |
| `KIDCTL_NINTENDO_INTERVAL` | Polling interval per family in seconds, minimum and default `60` |

The server needs outgoing HTTPS access to `accounts.nintendo.com`, `api.accounts.nintendo.com` and
`app.lp1.znma.srv.nintendo.net`.
