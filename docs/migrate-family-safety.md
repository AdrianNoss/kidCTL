# Switching from Microsoft Family Safety

An alternative to Microsoft Family Safety for Windows PCs: what Microsoft has announced, whether KidCTL suits your
family and how to move your rules over step by step.

## What changes

> [!NOTE]
> As of: Microsoft Learn, retrieved on 7 December 2026. Sources below under [Sources](#sources).

- In November 2026 Microsoft marked the **Family Safety app for Windows** as *deprecated*. It is planned for removal in
  a future Windows release; Microsoft gives no date there.
- The Family Safety **service** stays: according to Microsoft, you keep managing it in the Family Safety mobile app or
  in the web portal [account.microsoft.com/family](https://account.microsoft.com/family).
- According to the press, deprecated means: the app keeps working for now, but is no longer developed and may be
  removed in a later Windows release (gHacks).
- According to press reports, the Windows app is to be removed at the end of 2027 (TechRepublic, TechJournal).
  Microsoft's own list only says "a future OS release" – the date is not confirmed by Microsoft there.

So **nothing changes right away** for your family: the rules stay stored in the Microsoft service and keep applying.
You can plan a switch at your own pace.

## Is KidCTL right for you?

KidCTL is self-hosted parental control for **Windows and Linux**: the rules live on your own server, not in a cloud.
The child sees in the tray app which rules apply and how much time is left. The left column summarises Microsoft's own
description of Family Safety.

| Family Safety (according to Microsoft) | KidCTL |
|---|---|
| Screen time for devices (Windows, Xbox) | Daily quota per child, time windows, blocked times, time bank, school holidays and public holidays |
| Time limits for apps and games | App allow list, limits per app or category, game limit |
| Web and search filters in Microsoft Edge (other browsers are blocked) | DNS filter for all browsers, SafeSearch |
| Child asks for more screen time | Requests for time, apps and websites, plus chat in the tray app |
| Activity reports | Statistics for the last 14 days, usage report by email |
| Xbox and Android | **not covered** – keep Family Safety for these (Android also Google Family Link) |

KidCTL is a good fit if you want to control your children's Windows or Linux computers, keep the data with you and can
run a small server (or use the hosted version once it is available). KidCTL is **not** a fit if you mainly care about
Xbox or Android phones. You can combine both: KidCTL for the PC, Family Safety for Xbox and phone. KidCTL's limits are
listed under [Limitations and known gaps](limitations.md).

## Preparation

Before switching, write down the current rules from Family Safety (web portal or mobile app), ideally as a short list
per child:

- screen time per weekday and allowed hours
- limits for individual apps and games
- blocked and explicitly allowed websites
- exceptions you grant regularly (e.g. more time at the weekend)

## Set up KidCTL

Setup is covered in separate guides; here is just the order:

1. Set up the server: [Installation](installation.md) and [Server](server.md).
2. Add the children in the web interface.
3. Pair the Windows computer: [Child's computer (Windows)](child-windows.md).

## Move your rules

| In Family Safety | In KidCTL |
|---|---|
| Screen time per day | Child → *Times*: weekly template with daily quota per day ([Settings in the web interface](webui.md)) |
| Allowed hours | Child → *Times*: time window and up to three blocked times per day |
| Time limit for an app | Child → *Times*: limit for an app or a category |
| Time limit for games | Weekly template: "of which games" ([Games](games.md)) |
| Blocked apps | Apps in "Block" mode – only allowed apps start |
| Web filter and blocked websites | Internet: allow list with services or block list with blocklists, your own domains, SafeSearch |
| Requests from the child | arrive in the chat (with push), allow with one click |

![Weekly template with time windows and "of which games"](img/en/game-limit.webp)

Our tip: set apps to **Monitor only** for a week first. That way you see what the child uses before you switch to
"Block".

## Avoid duplicate rules

If Family Safety and KidCTL both run on the same computer, two systems apply: the child may be locked by both, and
requests end up in two places. So turn off the screen time and content rules in Family Safety for the Windows computer,
or stop managing the child there for this device. You can do this in the web portal
[account.microsoft.com/family](https://account.microsoft.com/family) or in the Family Safety app; Microsoft's help
describes the exact steps. Rules for Xbox and Android can stay in Family Safety.

## Account type

KidCTL works with **local accounts** and with **Microsoft accounts**: the account is mapped to the child by its
Windows identifier (SID); for Microsoft accounts the web interface shows the email address. There is no need to switch
to a local account. The child's account must be a standard user – KidCTL never restricts administrators.

> [!NOTE]
> With Microsoft accounts, KidCTL has so far only been checked in test VMs, not yet on real hardware. Feedback is
> welcome.

## Check

1. The child signs in on the Windows computer.
2. The tray app shows the remaining time; the device shows as connected in the web interface.
3. Test lock: in the web interface, choose **Lock now** for the child – the computer gets locked –, then unlock it
   again.
4. Open a blocked website and test the access request via the tray app.

## Sources

All sources retrieved on 7 December 2026.

- Microsoft Learn: [Deprecated features for Windows client](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features),
  entry "Family Safety app", deprecated November 2026 (primary source).
- Microsoft: [Microsoft Family Safety](https://www.microsoft.com/microsoft-365/family-safety) – feature description
  (primary source).
- gHacks, 25 November 2026: [Microsoft Deprecates Bluetooth File Transfers and the Family Safety App in Windows 11](https://www.ghacks.net/2026/11/25/microsoft-deprecates-bluetooth-file-transfers-and-the-family-safety-app-in-windows-11/)
  (press).
- TechRepublic, 25 November 2026: [Microsoft Plans to Remove Two More Windows Features](https://www.techrepublic.com/article/news-windows-bluetooth-mtp-family-safety-deprecation/)
  (press; names the end of 2027).
- TechJournal, updated 26 November 2026: [Microsoft Will Retire the Family Safety App From Windows](https://techjournal.org/windows-family-safety-app-retiring)
  (press; names the end of 2027).
