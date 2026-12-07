# Self-hosted parental control (Docker)

Self-host your parental control instead of using a cloud: the KidCTL server runs on your own server with Docker
Compose, and all of the family's data stays there.

## Why self-host

- **Your data stays with you:** rules, usage statistics and chat live in your own database, not with a provider.
  Names, chat, log, statistics and email addresses are encrypted per family.
- **No account with third parties:** parents sign in with a password and authenticator app or with a passkey.
- **Free software:** KidCTL is licensed under the AGPL-3.0; self-hosting is complete and free of charge.
- **No ads, no tracking.** The daily check for a new version sends no data about the family and can be turned off
  ([Updates](updates.md#version-and-whats-new)).

## What you need

- a Linux server with Docker and Docker Compose, reachable via your own subdomain with HTTPS (the included
  configuration expects Traefik as reverse proxy)
- a smartphone with an authenticator app for the parents' sign-in
- optionally SMTP access for emails (forgotten password, usage report)

## How it fits together

| Part | Job |
|---|---|
| Server (container `kidctl`) | Web interface for parents (also as an app on your phone), interface for the children's computers |
| Database (container `kidctl-db`) | PostgreSQL, only reachable by the server |
| Folder `./data` | Database, daily backups, blocklists, package repository |
| Child's computer | Agent on Windows or Linux, connects to your server |

## Setup in brief

1. Get the code, create `.env` with your own keys and start the server with `docker compose up -d --build`:
   [Server](server.md).
2. Create the first parent account and pair the children's computers: [Installation](installation.md).
3. Back up the `./data` folder externally: [Backup and restore](backup.md).
4. Get updates: [Updates](updates.md).

## Good to know

- You run the server yourself – updates, backups and availability are up to you.
- The children's computers keep working offline with the last known rules.
- If you would rather not run your own server: a hosted version is planned (roadmap, after 1.0).
