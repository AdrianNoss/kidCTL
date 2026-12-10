# Installation

Complete setup of KidCTL. The order matters because each part builds on the previous
one:

1. **[Server](server.md)**: parents' web interface, agent API and the signed packages for the child computers
   (prebuilt image, Docker behind Traefik) – short version in the [quick start](#quick-start-in-5-steps)
2. **Child's computer**: install the package, pair, assign users – [Linux](child-linux.md) or
   [Windows](child-windows.md)
3. **[Settings](webui.md)** in the web interface
4. **[Hardening](hardening.md)** against physical access

An [own package repository](package-repo.md) (built yourself and signed with your own key) is optional and only
needed by advanced users.

In the examples, `kids.example.org` stands for your own subdomain.

## Quick start in 5 steps

Requirement: Linux with Docker Compose 2.24 or later and a running Traefik (see [requirements](#requirements)). The
prebuilt image contains the server and the packages signed by kidCTL for all child computers; no build computer is
needed.

1. **Create the folder:**

   ```bash
   sudo mkdir -p /srv/kidctl/data && cd /srv/kidctl
   sudo chown 10001:10001 data
   ```

2. **Fetch the files** (`docker-compose.yml`, `docker-compose.image.yml`, `.env.example`):

   ```bash
   for f in docker-compose.yml docker-compose.image.yml .env.example; do
     sudo curl -fsSLO https://raw.githubusercontent.com/AdrianNoss/kidCTL/main/$f
   done
   sudo cp .env.example .env
   ```

3. **Fill in `.env`:** `SECRET_KEY`, `POSTGRES_PASSWORD`, `BASE_URL=https://kids.example.org`,
   `KIDCTL_HOST=kids.example.org` and the image with a fixed version:

   ```bash
   COMPOSE_FILE=docker-compose.yml:docker-compose.image.yml
   KIDCTL_IMAGE=ghcr.io/adriannoss/kidctl:<Version>
   ```

   Then generate and enter `KIDCTL_MASTER_KEY` (`docker compose run --rm kidctl python -m app.cli master-key`)
   and, if the Traefik network is not called `traefik`, adjust the name in `docker-compose.yml`. All variables:
   [Server](server.md#configuration-env).

4. **Start:**

   ```bash
   docker compose pull
   docker compose up -d
   ```

5. **Create the first account** and scan the QR code with the authenticator app:

   ```bash
   docker compose exec kidctl python -m app.cli create-parent
   ```

Then sign in at `https://kids.example.org` and set up the child computers. Updates: raise `<Version>` in `.env`,
then `docker compose pull` and `docker compose up -d`. Details on the image, updates and verifying its origin:
[Prebuilt image](server.md#prebuilt-image-ghcr).

## Requirements

| Component | Requirement |
|---|---|
| Server | Linux (amd64 or arm64) with Docker + Docker Compose 2.24 or later, a running **Traefik** with certresolver `letsencrypt` and middleware `secHeaders@file`, DNS record for the subdomain |
| Build computer (only for an [own repository](package-repo.md)) | Arch Linux with `base-devel`, `git`, `gnupg`, `rsync`, SSH access to the server; for Fedora/openSUSE also `rpm-tools` and `createrepo_c` |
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
