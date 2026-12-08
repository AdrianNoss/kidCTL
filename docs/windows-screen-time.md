# Screen time on a Windows PC without a Microsoft account

Limit screen time on Windows 10 and 11, even with a local account: step by step with KidCTL, without a Microsoft
account for the child and without a cloud.

## Why a local account is enough

KidCTL maps a Windows account to a child by its Windows identifier (SID). Whether it is a local account or a Microsoft
account makes no difference. The rules live on your own KidCTL server, not with Microsoft. Supported are Windows 10
(22H2) and Windows 11 (23H2 or later), x64, Home and Pro.

## Step by step

1. Set up a **KidCTL server** ([Installation](installation.md)) – or use an existing one.
2. Create an **account for the child**: Settings → Accounts → Other users, as a *standard user*. A local account is
   enough. KidCTL never restricts administrators.
3. **Add the child in the web interface** and create a pairing code under "Devices" → "Add device".
4. **Install KidCTL:** run the installer as administrator, enter the server address and pairing code (details:
   [Child's computer (Windows)](child-windows.md)).
5. **Map the account:** in the web interface, map the Windows account to the child under "User assignment" on the device.
6. **Set screen time:** under *Times* for the child, set the daily quota and allowed time windows per weekday,
   optionally blocked times, school holidays and a game limit ([Settings in the web interface](webui.md)).

## What happens on the computer

- The tray app shows the child the remaining time; shortly before the end there is a warning, then the child is
  signed out.
- Outside the allowed time KidCTL disables the account – signing in is blocked with every sign-in method, also in safe
  mode.
- The child can ask for more time via the tray app; you approve it in the chat of the web interface.
- If you like, add app control, the web filter, the game limit and the USB lock.

## Limits

- The installer is not code-signed yet; Windows SmartScreen asks on first start ([Code signing](code-signing.md)).
- Without a firmware password, any lock can be bypassed with a USB stick ([Hardening](hardening.md)).
- More: [Limitations and known gaps](limitations.md#windows).

If you use Microsoft Family Safety today, see [Switching from Microsoft Family Safety](migrate-family-safety.md).
