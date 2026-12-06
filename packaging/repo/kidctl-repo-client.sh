#!/usr/bin/env bash
# Kinderrechner: kidctl-Repository einrichten (als root).
#
#   kidctl-repo-client.sh <REPO-URL> <FINGERABDRUCK> [--apply]
#   z. B. kidctl-repo-client.sh https://app.kidctl.de/repo 0123…ABCD --apply
#
# Lädt den öffentlichen Schlüssel und prüft ihn gegen den angegebenen Fingerabdruck (aus
# kidctl-repo-key.sh).
# Arch: vertraut ihm lokal (pacman-key --lsign-key) und trägt [kidctl] in /etc/pacman.conf ein (Sicherung
#   pacman.conf.kidctl.bak, idempotent). Danach: pacman -Syu kidctl kidctl-plasma (bzw. kidctl-gnome).
# Debian/Ubuntu/Mint/Pop!_OS: legt den Schlüssel als /etc/apt/keyrings/kidctl.asc ab und trägt das Repo
#   <URL>/deb in /etc/apt/sources.list.d/kidctl.sources ein (nur mit diesem Schlüssel gültig). Danach:
#   apt install kidctl kidctl-gnome (bzw. kidctl-plasma).
# Fedora (dnf) / openSUSE (zypper): importiert den Schlüssel ins rpm (/etc/pki/rpm-gpg/RPM-GPG-KEY-kidctl) und
#   trägt das Repo <URL>/rpm als kidctl.repo ein (Signaturprüfung für Pakete und Metadaten). Danach:
#   dnf install kidctl kidctl-plasma (bzw. zypper install …; kidctl-gnome für GNOME).
set -euo pipefail

URL="${1:-}"; FPR="${2:-}"
APPLY=0; [[ "${3:-}" == "--apply" ]] && APPLY=1
CONF="${KIDCTL_PACMAN_CONF:-/etc/pacman.conf}"
die() { echo "Fehler: $*" >&2; exit 1; }
run() { if (( APPLY )); then "$@"; else printf '[dry-run]'; printf ' %q' "$@"; echo; fi; }
[[ -n "$URL" && -n "$FPR" ]] || { sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
URL="${URL%/}"; FPR="${FPR// /}"; FPR="${FPR^^}"
(( APPLY )) && [[ $EUID -ne 0 ]] && die "als root ausführen"

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$URL/kidctl-repo.asc" -o "$tmp/key.asc" || die "Schlüssel nicht abrufbar: $URL/kidctl-repo.asc"
got="$(gpg --homedir "$tmp" --batch --with-colons --import-options show-only --import "$tmp/key.asc" 2>/dev/null \
       | awk -F: '/^fpr:/ {print $10; exit}')"
[[ "$got" == "$FPR" ]] || die "Fingerabdruck passt nicht! erwartet $FPR, erhalten ${got:-nichts}"
echo "Schlüssel geprüft: $got"

if [[ -f /etc/debian_version ]] && command -v apt-get >/dev/null; then
  sources=/etc/apt/sources.list.d/kidctl.sources
  entry="# kidctl – Parental Control (verwaltet von kidctl-repo-client.sh)
Types: deb
URIs: $URL/deb
Suites: stable
Components: main
Signed-By: /etc/apt/keyrings/kidctl.asc"
  run install -d -m 755 /etc/apt/keyrings
  run install -m 644 "$tmp/key.asc" /etc/apt/keyrings/kidctl.asc
  if (( APPLY )); then
    printf '%s\n' "$entry" > "$sources"
    echo "Repo in $sources eingetragen"
  else
    echo "[dry-run] schreibe $sources:"; printf '%s\n' "$entry" | sed 's/^/    /'
  fi
  run apt-get update
  exit 0
fi

if command -v dnf >/dev/null || command -v zypper >/dev/null; then
  keyfile=/etc/pki/rpm-gpg/RPM-GPG-KEY-kidctl
  if command -v dnf >/dev/null; then repofile=/etc/yum.repos.d/kidctl.repo; else repofile=/etc/zypp/repos.d/kidctl.repo; fi
  entry="# kidctl – Parental Control (verwaltet von kidctl-repo-client.sh)
[kidctl]
name=kidCTL Parental Control
type=rpm-md
baseurl=$URL/rpm
enabled=1
autorefresh=1
gpgcheck=1
repo_gpgcheck=1
pkg_gpgcheck=1
gpgkey=file://$keyfile"
  run install -d -m 755 /etc/pki/rpm-gpg
  run install -m 644 "$tmp/key.asc" "$keyfile"
  run rpm --import "$keyfile"
  if (( APPLY )); then
    printf '%s\n' "$entry" > "$repofile"
    command -v restorecon >/dev/null && restorecon "$repofile" "$keyfile" 2>/dev/null || true
    echo "Repo in $repofile eingetragen"
  else
    echo "[dry-run] schreibe $repofile:"; printf '%s\n' "$entry" | sed 's/^/    /'
  fi
  if command -v dnf >/dev/null; then
    run dnf -y makecache --repo=kidctl
  else
    run zypper --non-interactive refresh kidctl
  fi
  exit 0
fi

run pacman-key --add "$tmp/key.asc"
run pacman-key --lsign-key "$FPR"
if grep -q '^\[kidctl\]' "$CONF"; then
  echo "[kidctl] bereits in $CONF"
else
  block=$'\n# kidctl – Parental Control (verwaltet von kidctl-repo-client.sh)\n[kidctl]\nSigLevel = Required DatabaseRequired\nServer = '"$URL"
  if (( APPLY )); then
    [[ -e "$CONF.kidctl.bak" ]] || cp -a "$CONF" "$CONF.kidctl.bak"
    printf '%s\n' "$block" >> "$CONF"
    echo "[kidctl] in $CONF eingetragen (Sicherung $CONF.kidctl.bak)"
  else
    echo "[dry-run] an $CONF anhängen:"; printf '%s\n' "$block" | sed 's/^/    /'
  fi
fi
run pacman -Sy
