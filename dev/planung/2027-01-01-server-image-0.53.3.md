# Server-Image 0.53.3 – Test des veröffentlichten Images (Stufe 5E)

Stand: 2027-01-01, lokal mit podman rootless. Ablauf wie in
[2026-12-10-server-image-stufe-5e.md](2026-12-10-server-image-stufe-5e.md). **Ergebnis: 0 Fehler.**

| | |
|---|---|
| Image-Lauf | `image.yml`, Run 53188903646 |
| Index-Digest | `sha256:479b1ea00b4a701e728614c9c460009307f8ef79ee06bd41b2b99e1646002b09` (`0.53.3`, `0.53`, `latest`) |
| Pull ohne Anmeldung | amd64 und arm64 |
| Attestierung | `gh attestation verify` rc=0, Quelle `refs/tags/v0.53.3`; Gegenprobe mit fremdem Repo rc=1 |
| `dev/image-smoke.sh … --parts AB` (amd64, Teil B auf zwei Läufe verteilt) | bestanden: Start, Auslieferung, Arch, Ubuntu, Debian, Fedora, Tumbleweed, Windows-Updateprüfung |
| `dev/image-smoke.sh … --start-only --platform linux/arm64` | bestanden |

Nicht geprüft: Teil C (Upgrade vom Vorgänger-Image).
