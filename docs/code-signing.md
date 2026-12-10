# Code signing policy

**English** · [Deutsch](code-signing.de.md)

**Status:** The Windows installers are currently **not code-signed** (Authenticode). An application to
the SignPath Foundation was declined in November 2026 because the project is not yet well known; we
plan to apply again later. Until then, Windows SmartScreen asks for confirmation on first launch.

## How Windows installers are built

The Windows installer `KidCTL-Setup-<version>.exe` is built from this repository by the GitHub Actions
workflow [`.github/workflows/release.yml`](../.github/workflows/release.yml) on a GitHub-hosted runner
(`packaging/windows/build.py ci`). Each [release](https://github.com/AdrianNoss/kidCTL/releases) lists
the installer's SHA-256 and links the build run. The workflow is prepared to submit the installer for
signing once a signing service is available; only builds from this workflow would ever be signed.

The installer bundles third-party components unchanged and unsigned by us: the embeddable Python
distribution (signed by the Python Software Foundation), Python wheels from PyPI and Unbound from
NLnet Labs. All are pinned with SHA-256 in [`packaging/windows/vendor.lock`](../packaging/windows/vendor.lock).

Linux packages are signed separately with the project's own GPG key (pacman, APT and RPM repository); Windows
auto-updates are additionally verified by the agent with an Ed25519 signature of `latest.json`.

## Who signs the packages?

The [prebuilt server image](server.md#prebuilt-image-ghcr) contains the packages for the child computers. For them:

- **Adrian Noss signs them locally** on a private computer. The keys are never on GitHub, in CI or on a server.
- **The server is only the transport.** It serves the packages but cannot change them without breaking the
  signature.
- **The child computers verify the signature themselves:** pacman, APT and dnf/zypper against the repository key, the
  Windows agent against the Ed25519 key in the installer. A modified package is rejected.
- **If you don't want that,** run an [own package repository](package-repo.md) with your own key; on your server it
  takes precedence over the packages from the image.

Fingerprint of the repository key (OpenPGP, Ed25519, "kidctl Paketsignatur"):

```text
049DED50D025A2E36CDE1C6A7311C0B35F823184
```

The public key is in the repository at [`packaging/repo/kidctl-repo.asc`](../packaging/repo/kidctl-repo.asc). The web
interface shows the fingerprint when adding a device; it must match this one. Before every build, the image workflow
checks all signatures against this pinned key and aborts otherwise.

## Team and roles

| Role | Members |
|---|---|
| Committers and reviewers | [Adrian Noss](https://github.com/AdrianNoss) |
| Approvers | [Adrian Noss](https://github.com/AdrianNoss) |

Changes from anyone outside the team (pull requests) are reviewed by a committer before merging.
Releases are approved manually by an approver. All team members use multi-factor authentication for
GitHub.

## Privacy

KidCTL does not transfer any information to networked systems other than the KidCTL server that the
person installing it specifies (the parents' own, self-hosted server). The agent on the child's
computer sends usage times, blocked actions, the list of installed programs, local user names and
chat messages to that server and fetches rules and updates from it. There is no telemetry and no
connection to the KidCTL developers or other third parties. The only exception: once a day, the server asks
`https://kidctl.de/version.json` for the latest version, without identifiers (turn off with `UPDATE_CHECK=0`). The web filter's block lists are downloaded
by the server from the list providers selected by the parents.

Because KidCTL is parental-control software, it is meant to be installed by a parent or administrator
on a child's computer, with the child's knowledge: the tray app shows the remaining time and the
active rules. Uninstalling (Settings → Apps, as administrator) re-enables all accounts that KidCTL
locked and removes the service, firewall rules and data.

## Reporting

Security issues: please report them confidentially as described in the [security policy](../SECURITY.md) –
never as a public issue.
