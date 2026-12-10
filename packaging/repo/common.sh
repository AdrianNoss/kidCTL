# Gemeinsame Einstellungen der Repo-Skripte (wird per „source“ geladen).
# Die Variablen nutzen die aufrufenden Skripte (SC2034).
# shellcheck shell=bash disable=SC2034
REPO_HOME="${KIDCTL_REPO_HOME:-$HOME/.local/share/kidctl-repo}"
export GNUPGHOME="$REPO_HOME/gnupg"
REPO_DIR="$REPO_HOME/repo"
REPO_NAME=kidctl
KEY_UID="${KIDCTL_GPG_UID:-kidctl Paketsignatur <pakete@kids.nossco.de>}"
PUBKEY_NAME=kidctl-repo.asc

APPLY=0
CHANNEL=release   # --dev: Paketkanal der Testinstanz (eigenes Repo repo-dev, eigenes Ziel, Workflow prerelease.yml)
for a in "$@"; do
  [[ "$a" == "--apply" ]] && APPLY=1
  [[ "$a" == "--dev" ]] && CHANNEL=dev
done
[[ "$CHANNEL" == dev ]] && REPO_DIR="$REPO_HOME/repo-dev"
run() { if (( APPLY )); then "$@"; else printf '[dry-run]'; printf ' %q' "$@"; echo; fi; }
die() { echo "Fehler: $*" >&2; exit 1; }

fingerprint() {
  # „|| true“: fehlt der GPG-Ordner, endet gpg mit Fehler – sonst bräche set -e ohne Meldung ab
  gpg --batch --with-colons --list-secret-keys 2>/dev/null | awk -F: '/^fpr:/ {print $10; exit}' || true
}
