# Parental control on Linux

Parental control for Ubuntu, Linux Mint, Debian, Arch, Fedora and openSUSE: what KidCTL controls on your child's Linux
computer, which desktops it supports and where the limits are.

## What KidCTL can do on Linux

- **Screen time:** daily quota per child, allowed time windows, blocked times (e.g. during school), school holidays
  and public holidays, time bank. When time is up, there is a warning and then the child is signed out.
- **Login lock:** outside the allowed time the child cannot sign in.
- **Apps:** monitor first, then allow only approved apps – including Flatpak and Snap apps. Limits per app or
  category, e.g. for the browser.
- **Games:** a separate game limit for Steam, Heroic, Lutris and Bottles ([Games](games.md)).
- **Web filter:** DNS filter for all browsers, with an allow list or blocklists and SafeSearch.
- **USB drives:** sticks and external hard drives only after parents allow them.
- **Tray app:** the child sees remaining time and rules, asks for more time or access and chats with the parents.

You set all rules in the web interface, also from your phone ([Settings in the web interface](webui.md)). If the
computer is offline, the last known rules keep applying.

## Supported systems and desktops

| System | Desktop |
|---|---|
| Arch Linux | KDE Plasma or GNOME (Wayland) |
| Debian 13, Ubuntu 24.04/26.04, Kubuntu, Linux Mint, Pop!_OS | GNOME or KDE Plasma (Wayland) |
| Fedora | KDE Plasma or GNOME |
| openSUSE Tumbleweed, Leap 16 | KDE Plasma (GNOME without tray icon) |

Other desktops (e.g. Cinnamon, XFCE) and X11 are not supported. Fedora and openSUSE are new and so far only checked in
test VMs.

## Setup in brief

1. Set up a KidCTL server ([Installation](installation.md)) – or use an existing one.
2. Create a normal user account without administrator rights for each child. KidCTL never restricts accounts in
   `sudo`, `wheel` or `admin`.
3. Add the package repository, install the package and pair the computer: [Child's computer (Linux)](child-linux.md).
4. In the web interface, map the accounts to the children and set the rules.

After that, updates arrive with the normal system update.

## Honest limits

- **Physical access:** anyone who boots from a USB stick (live system) or changes something in the boot menu bypasses
  any software lock. [Hardening](hardening.md) helps: firmware and boot loader password, lock root.
- **No idle detection:** time runs as long as the child is signed in.
- More restrictions per desktop and distribution are listed under [Limitations and known gaps](limitations.md#linux).
