# Installation

Complete setup of KidCTL. The order matters because each part builds on the previous
one:

1. **[Server](server.md)**: parents' web interface and agent API (Docker behind Traefik)
2. **[Package repository](package-repo.md)**: signed packages for the child computers, pacman, APT and RPM
   (signed on your own computer)
3. **Child's computer**: install the package, pair, assign users – [Linux](child-linux.md) or
   [Windows](child-windows.md)
4. **[Settings](webui.md)** in the web interface
5. **[Hardening](hardening.md)** against physical access

In the examples, `kids.example.org` stands for your own subdomain.

## Requirements

| Component | Requirement |
|---|---|
| Server | Linux with Docker + Docker Compose, a running **Traefik** with certresolver `letsencrypt` and middleware `secHeaders@file`, DNS record for the subdomain |
| Build computer | Arch Linux with `base-devel`, `git`, `gnupg`, `rsync`, SSH access to the server; for Fedora/openSUSE also `rpm-tools` and `createrepo_c` |
| Child's computer (Linux) | **Arch Linux** with KDE Plasma (SDDM) and/or GNOME (GDM), each on Wayland, or **Debian 13, Ubuntu 24.04/26.04 and derivatives** (Kubuntu, Linux Mint, Pop!_OS) with GNOME or Plasma; 64-bit PCs (amd64), internet access, an admin account with `sudo` – see [Child's computer (Linux)](child-linux.md) |
| Child's computer (Fedora, openSUSE) | **Fedora 44/45** (KDE Edition or Workstation with GNOME) or **openSUSE Tumbleweed / Leap 16** (KDE Plasma; with GNOME without tray icon), SELinux stays enabled; 64-bit PCs (amd64), internet access, an admin account with `sudo`. New and so far only checked in test VMs – see [Child's computer (Linux)](child-linux.md) |
| Child's computer (Windows) | **Windows 10 22H2 / Windows 11 23H2 or later** (Home or Pro, x64, no ARM) with an administrator account and internet access – see [Child's computer (Windows)](child-windows.md) |
| Parents | Smartphone with an authenticator app (TOTP, e.g. Aegis, Google Authenticator) |

## Hardening

Without hardening, every software lock can be bypassed with a USB stick or the boot menu. At least
lock root and set firmware and boot loader passwords: [Hardening](hardening.md).

## Operation

- [Updates](updates.md)
- [Backup and restore](backup.md)
- [Data retention](retention.md)
- [Switching to PostgreSQL (one-time)](postgresql-migration.md)
- [Uninstalling (child's computer)](uninstall.md)
- [Games (Steam, Heroic)](games.md)
