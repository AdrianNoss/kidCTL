# Server-Image 0.53.2 – Test des veröffentlichten Images (Stufe 5E)

Stand: 2027-01-01, lokal mit podman rootless. Ablauf wie in
[2026-12-10-server-image-stufe-5e.md](2026-12-10-server-image-stufe-5e.md). **Ergebnis: 0 Fehler.**

| | |
|---|---|
| Image-Lauf | `image.yml`, Run 53026138631 |
| Index-Digest | `sha256:abb5a5f418cb71c569e263211a8acf9d51e3a034e954d52aa9d2e4d313eea8a5` (`0.53.2`, `0.53`, `latest`) |
| Pull ohne Anmeldung | amd64 und arm64 |
| Attestierung | `gh attestation verify` rc=0, Quelle `refs/tags/v0.53.2`; Gegenprobe mit fremdem Repo rc=1 |
| `dev/image-smoke.sh … --parts AB` (amd64) | bestanden: Start, Auslieferung, Arch, Ubuntu, Debian, Fedora, Tumbleweed, Windows-Updateprüfung |
| `dev/image-smoke.sh … --start-only --platform linux/arm64` | bestanden |

Nicht geprüft: Teil C (Upgrade vom Vorgänger-Image).
