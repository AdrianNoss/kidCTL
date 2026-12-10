---
title: "Prebuilt server image: start kidCTL in 5 minutes"
date: 2026-12-10
draft: true
# version: "X.Y.0" – set by Adrian when moving to main; then also adjust file name/date and remove draft
summary: "The kidCTL server now comes as a prebuilt Docker image for amd64 and arm64 – including the signed packages for all child computers. No build computer, no key of your own."
---

- **Prebuilt image:** every release provides the server as a container image (`ghcr.io/adriannoss/kidctl`) for amd64
  and arm64. Fetch the files, fill in `.env`, `docker compose pull` and `up -d` – done. The steps are in the
  [quick start](/docs/installation/#quick-start-in-5-steps).
- **Packages for the child computers included:** the image contains the signed packages for Arch, Debian, Ubuntu,
  Fedora, openSUSE and the Windows installer. The child computers install and update directly from your server; a
  build computer and a key of your own are no longer needed.
- **Verifiable:** Adrian signs the packages locally, and the child computers verify the signature themselves – the
  server is only the transport. The fingerprint and everything else is explained in
  [Who signs the packages?](/docs/code-signing/#who-signs-the-packages); the image's origin can be verified with
  `gh attestation verify`.
- **Updates:** raise the version in `.env`, `docker compose pull` and `docker compose up -d`. If you prefer to build
  yourself or run an [own package repository](/docs/package-repo/), you still can.

arm64 has so far only been tested under emulation, not yet on real ARM hardware – feedback is welcome.
Thanks to Catriel Müller for the idea and the first draft.
