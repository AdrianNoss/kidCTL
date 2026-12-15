# Server-Image 0.53.0 – Test des veröffentlichten Images (Stufe 5E)

Stand: 2026-12-10. Lokal auf dem Entwicklungsrechner (Arch/CachyOS, podman rootless, qemu-user-static für arm64).
Geprüft wurde nur das veröffentlichte Image. Nichts wurde nach GHCR gepusht. Es wurde nicht gegen app.kidctl.de,
dev.kidctl.de oder kids.nossco.de getestet.

**Ergebnis: alle Prüfungen bestanden, 0 Fehler.**

## Gegenstand

| | |
|---|---|
| Release | `v0.53.0`, Asset `kidctl-repo-0.53.0.tar.zst` (+ `.sha256`) |
| Image-Lauf | `image.yml`, Run 48654484790 (Auslöser `release`) |
| Image | `ghcr.io/adriannoss/kidctl:0.53.0` (auch `:0.53`, `:latest`) |
| Index-Digest | `sha256:dabc5b2232e632f83be84511b94b68ab4132b7703c461936cad33360a24b0931` |
| amd64-Manifest | `sha256:ea5862c013629be1820cc05bc0edb21ae4fe721e48e22dc2d1d0fb53ac5203b3` |
| arm64-Manifest | `sha256:b7465d74dfd675b488a6e5833a6ace0d74f373a2ad2f172669c193d4614db6da` |
| Feste Anker | `packaging/repo/kidctl-repo.fpr` = `049DED50D025A2E36CDE1C6A7311C0B35F823184`, `packaging/windows/update-key.pub` |

## 1. Pull ohne Anmeldung

```bash
echo '{}' > auth.json; export REGISTRY_AUTH_FILE=$PWD/auth.json
podman login --get-login ghcr.io          # → Error: not logged into ghcr.io
podman pull --platform linux/amd64 ghcr.io/adriannoss/kidctl:0.53.0
podman pull --platform linux/arm64 ghcr.io/adriannoss/kidctl:0.53.0
```

- Beide Pulls ohne Anmeldung erfolgreich, jeweils etwa 20 s.
- Ein anonymes Token von `ghcr.io/token` reicht.
- `0.53.0`, `0.53` und `latest` liefern denselben Index-Digest (`dabc5b22…`).
- Der Index enthält amd64, arm64 und zwei Attestierungs-Manifeste (`unknown/unknown`).

| Plattform | Download (Schichten komprimiert) | entpackt |
|---|---|---|
| linux/amd64 | 207,0 MB (12 Schichten, Repo-Schicht ≈ 80 MB) | 477 MB |
| linux/arm64 | 207,0 MB | 522 MB |

> Hinweis: Die Notiz zu Stufe 3/5 nannte für 0.52.1 etwa 155 MB Download und 437 MB entpackt. 0.53.0 ist
> größer, weil das Repo jetzt ≈ 78 MB hat (Windows-Installer 0.53.0 plus Vorgänger) statt ≈ 41 MB.

## 2. Herkunft (Attestierung)

```bash
gh attestation verify oci://ghcr.io/adriannoss/kidctl:0.53.0 --repo AdrianNoss/kidCTL   # rc=0, 7 s
```

Auszug aus `--format json`:

- predicateType `https://slsa.dev/provenance/v1`
- Subject sha256 `dabc5b22…0931`, also der Index-Digest
- Quelle `https://github.com/AdrianNoss/kidCTL`, `refs/tags/v0.53.0`
- Signer `.github/workflows/image.yml@refs/tags/v0.53.0`
- Lauf `actions/runs/48654484790/attempts/1`, Trigger `release`

Gegenprobe: `--repo AdrianNoss/nicht-kidctl` → rc=1.

## 3. Release-Asset gegen die festen Anker

```bash
gh release download v0.53.0 -R AdrianNoss/kidCTL -p 'kidctl-repo-0.53.0.tar.zst*'
sha256sum -c kidctl-repo-0.53.0.tar.zst.sha256           # OK
tar --zstd -xf kidctl-repo-0.53.0.tar.zst -C repo
dev/verify-repo.sh repo 0.53.0                           # ohne KIDCTL_TEST_*; rc=0, < 1 s
```

Gekürzte Ausgabe:

```
ok  Signatur kidctl-0.53.0-1-any.pkg.tar.zst  (+ gnome, plasma)
ok  Signatur deb/dists/stable/InRelease, Release.gpg, rpm/repodata/repomd.xml.asc
ok  Signatur rpm/kidctl{,-gnome,-plasma,-selinux}-0.53.0-1.noarch.rpm
ok  pacman-DB: 3 Pakete · APT: 3 Pakete · RPM: 4 Pakete, Version 0.53.0
ok  Windows: latest.json signiert, KidCTL-Setup-0.53.0.exe SHA-256 ok
Repo geprüft: Version 0.53.0, Schlüssel 049DED50D025A2E36CDE1C6A7311C0B35F823184
```

## 4. Smoke-Test mit festen Ankern (ohne `--fpr`/`--update-key`)

```bash
CONTAINER=podman dev/image-smoke.sh ghcr.io/adriannoss/kidctl:0.53.0 --platform linux/amd64 --parts AB    # rc=0, 54 s
CONTAINER=podman dev/image-smoke.sh ghcr.io/adriannoss/kidctl:0.53.0 --platform linux/amd64 --parts A \
  --repo repo                                                                                              # rc=0, 9 s
CONTAINER=podman dev/image-smoke.sh ghcr.io/adriannoss/kidctl:0.53.0 --platform linux/arm64 --start-only   # rc=0, 36 s
```

Gekürzte Ausgabe des Laufs „AB“ auf amd64:

```
ok  /healthz 200 · Anmeldeseite 200
A1  ok UID 10001 · keine Capabilities · no-new-privileges · alembic_version gesetzt · security.txt 200
A2  ok 9 Dateien identisch (kidctl-repo.asc, kidctl.db(.sig), InRelease, repomd.xml(.asc), latest.json(.sig),
       KidCTL-Setup-0.53.0.exe)
A3  ok Paketquelle Image, Linux/Windows aktuell = 0.53.0 · /repo/ zeigt Fingerabdruck
B1  ok archlinux: pacman -Sy, -Sw kidctl (Signatur), falscher Fingerabdruck abgelehnt
B2  ok ubuntu:24.04, debian:12: apt-get update (InRelease), apt-get download kidctl_0.53.0-1
B3  ok fedora: dnf makecache (repo_gpgcheck), rpm -K digests signatures OK
B3  ok opensuse/tumbleweed: zypper refresh (repo_gpgcheck), rpm -K digests signatures OK
B4  ok Windows-Updater: gültig 0.53.0, Installer geprüft; verändertes Byte abgelehnt („Signatur ungültig“)
== Ergebnis: Teile AB, linux/amd64, Image 477 MB (entpackt), 53 s, Fehler: 0
```

- **A2 gegen das Asset:** Der zweite Lauf mit `--repo` vergleicht die Auslieferung mit dem unabhängig geprüften
  Release-Asset und nicht mit `/srv/repo` aus demselben Image: 9 von 9 Dateien identisch, 0 Fehler.
- **`/srv/repo` im Image:**
  - 37 Dateien, Eigentümer `root:root`, Verzeichnis `dr-xr-xr-x`.
  - Schreibbar ist kein Eintrag außer den vier relativen pacman-Symlinks (`kidctl.db` → `kidctl.db.tar.zst` usw.,
    `lrwxrwxrwx` ist bei Symlinks normal).
- **arm64 unter QEMU:**
  - `uname -m` = `aarch64`.
  - `/healthz` und die Anmeldeseite antworten mit 200, gestartet in 35 s, 0 Fehler.
  - Nur emuliert, nicht auf ARM-Hardware: Die Restrisiko-Notiz bleibt.

## Nicht geprüft

- Teil C (Vorrang eigenes Repo, Upgrade-Pfad) wurde in Stufe 5D lokal geprüft. Das Arbeitspaket sieht ihn für 5E
  nicht vor.
- Der docker-Pfad von `image-smoke.sh` wurde nicht geprüft, nur podman.
- Trivy-Ergebnis und Code Scanning gehören zum Workflow-Lauf und waren laut Planung grün. Hier nicht erneut geprüft.
