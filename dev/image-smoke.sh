#!/usr/bin/env bash
# Smoke-Test des Server-Images mit eingebautem Paket-Repo (Stufe 5 des Image-Arbeitspakets). Läuft lokal (podman
# oder docker) und im Image-Workflow (nur Teil A bzw. --start-only). Startet alles in Wegwerf-Containern auf
# 127.0.0.1 – nie gegen app.kidctl.de, dev.kidctl.de oder kids.nossco.de, pusht nichts.
#
#   dev/image-smoke.sh <IMAGE> [Optionen]
#
#   --parts ABC          Teile (Standard: A). A Start/Auslieferung, B Kinderrechner, C eigenes Repo + Upgrade
#   --repo DIR           entpacktes Release-Asset: Auslieferung byte-genau dagegen prüfen (sonst gegen /srv/repo)
#   --start-only         nur starten: Anmeldeseite und /healthz 200 (arm64 unter QEMU im Workflow)
#   --platform P         z. B. linux/arm64 (QEMU/binfmt nötig)
#   --old-image IMG      Teil C2: Vorgänger-Image für den Upgrade-Pfad (ohne: C2 übersprungen)
#   --distros "…"        Teil B: Auswahl aus arch ubuntu debian fedora tumbleweed windows (Standard: alle)
#   --fpr FPR            NUR TESTS (Wegwerfschlüssel): Repo-Fingerabdruck statt packaging/repo/kidctl-repo.fpr
#   --update-key FILE    NUR TESTS: Ed25519-Update-Schlüssel statt packaging/windows/update-key.pub
#
# Container-Werkzeug: $CONTAINER, sonst docker, sonst podman. Braucht curl, python3, gpg (Teil C).
# shellcheck disable=SC2015,SC2016,SC2329  # ok() scheitert nie; $… in Container-Skripten absichtlich; cleanup per trap
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
export LC_ALL=C

IMAGE=""; PARTS=A; REPO=""; START_ONLY=0; PLATFORM=""; OLD=""; FPR=""; UPDATE_KEY=""
DISTROS="arch ubuntu debian fedora tumbleweed windows"
usage() { sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
while (($#)); do
  case "$1" in
    --parts) PARTS="$2"; shift ;;
    --repo) REPO="$(cd "$2" && pwd)"; shift ;;
    --start-only) START_ONLY=1 ;;
    --platform) PLATFORM="$2"; shift ;;
    --old-image) OLD="$2"; shift ;;
    --distros) DISTROS="$2"; shift ;;
    --fpr) FPR="$2"; shift ;;
    --update-key) UPDATE_KEY="$2"; shift ;;
    -h|--help) usage ;;
    -*) echo "unbekannte Option: $1" >&2; usage ;;
    *) [[ -z "$IMAGE" ]] && IMAGE="$1" || usage ;;
  esac
  shift
done
[[ -n "$IMAGE" ]] || usage
if [[ -z "$FPR" ]]; then
  [[ -f "$ROOT/packaging/repo/kidctl-repo.fpr" ]] || { echo "packaging/repo/kidctl-repo.fpr fehlt – für Tests --fpr angeben" >&2; exit 2; }
  FPR="$(tr -d ' \n' < "$ROOT/packaging/repo/kidctl-repo.fpr")"
fi
FPR="${FPR^^}"; FPR="${FPR// /}"
[[ "$FPR" =~ ^[0-9A-F]{40}$ ]] || { echo "Fingerabdruck ungültig: $FPR" >&2; exit 2; }
UPDATE_KEY="${UPDATE_KEY:-$ROOT/packaging/windows/update-key.pub}"
CT="${CONTAINER:-}"
[[ -n "$CT" ]] || { command -v docker >/dev/null && CT=docker || CT=podman; }
plat=(); [[ -n "$PLATFORM" ]] && plat=(--platform "$PLATFORM")

T0=$SECONDS
ID="kidctl-smoke-$$"; DB="$ID-db"; APP="$ID-app"
# Alle Container teilen den Netz-Namespace der DB (--network container:…): Server unter 127.0.0.1:8000, ohne
# eigenes Bridge-Netz (geht mit docker und rootless podman gleich); veröffentlicht wird nur auf 127.0.0.1
NET="container:$DB"
WORK="$(mktemp -d)"; DATA="$WORK/data"
FAILS=0
ok()   { echo "  ok    $*"; }
fail() { echo "  FEHLER $*" >&2; FAILS=$((FAILS + 1)); }
step() { echo "== $* ($((SECONDS - T0)) s)"; }
cleanup() {
  # Nacheinander: podman entfernt die DB nicht, solange die App an ihrem Netz hängt; -v: anonymes Volume von postgres
  $CT rm -f -v "$APP" >/dev/null 2>&1 || true
  $CT rm -f -v "$DB" >/dev/null 2>&1 || true
  # Dateien des Containers (UID 10001, bei podman rootless eine Unter-UID) mit entfernen
  if [[ "$CT" == podman ]]; then podman unshare rm -rf "$WORK" 2>/dev/null || true; else rm -rf "$WORK" 2>/dev/null || true; fi
}
trap cleanup EXIT

# Datenordner wie ./data im Compose-Stack; repo/ vorab anlegen, damit Teil C dort schreiben kann
mkdir -p "$DATA/repo"; chmod 0777 "$DATA" "$DATA/repo"
PGPASS="smoke-$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
SECRET="$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
MASTER="$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("="))')"
ENVS=(-e "SECRET_KEY=$SECRET" -e "KIDCTL_MASTER_KEY=$MASTER" -e "BASE_URL=http://127.0.0.1"
      -e "DATABASE_URL=postgresql+psycopg://kidctl:$PGPASS@127.0.0.1:5432/kidctl" -e "UPDATE_CHECK=0")

step "Datenbank (postgres:17)"
$CT run -d --name "$DB" -p 127.0.0.1::8000 -e POSTGRES_USER=kidctl -e POSTGRES_DB=kidctl -e "POSTGRES_PASSWORD=$PGPASS" \
  docker.io/library/postgres:17 >/dev/null
for _ in $(seq 60); do $CT exec "$DB" pg_isready -U kidctl -d kidctl >/dev/null 2>&1 && break; sleep 1; done
$CT exec "$DB" pg_isready -U kidctl -d kidctl >/dev/null || { echo "Datenbank startet nicht" >&2; exit 1; }

PORT=""
start_app() {   # start_app <image>: wie docker-compose.yml (cap_drop ALL, no-new-privileges, 1 GB, ./data:/data)
  $CT rm -f "$APP" >/dev/null 2>&1 || true
  $CT run -d --name "$APP" "${plat[@]}" --network "$NET" \
    --cap-drop ALL --security-opt no-new-privileges --memory 1g -v "$DATA:/data" "${ENVS[@]}" "$1" >/dev/null
  PORT="$($CT port "$DB" 8000/tcp | head -n1 | sed 's/.*://')"
  local wait=120; [[ -n "$PLATFORM" ]] && wait=600   # QEMU ist langsam
  for _ in $(seq "$wait"); do
    curl -fsS -o /dev/null "http://127.0.0.1:$PORT/healthz" 2>/dev/null && return 0
    $CT inspect -f '{{.State.Running}}' "$APP" 2>/dev/null | grep -q true || break
    sleep 1
  done
  echo "Server startet nicht:" >&2; $CT logs --tail 40 "$APP" >&2 || true; exit 1
}
U() { echo "http://127.0.0.1:$PORT$1"; }
code() { curl -s -o /dev/null -w '%{http_code}' "$(U "$1")"; }
appver() { $CT exec "$APP" python -c 'from app.release_notes import RELEASES; print(RELEASES[0]["version"])'; }

# ---------- C2 (Teil 1): Vorgänger-Image auf frischer DB ----------
if [[ "$PARTS" == *C* && -n "$OLD" ]]; then
  step "C2 Upgrade-Pfad: Vorgänger $OLD"
  start_app "$OLD"
  OLDVER="$(appver)"
  $CT exec -e KIDCTL_BOOTSTRAP_USER=smoke -e KIDCTL_BOOTSTRAP_PASSWORD=smoke-passwort-123 "$APP" \
    python -m app.cli create-parent >/dev/null && ok "Vorgänger $OLDVER läuft, Eltern-Account smoke angelegt" \
    || fail "create-parent im Vorgänger"
fi

step "Start $IMAGE ${PLATFORM:+($PLATFORM)}"
start_app "$IMAGE"
[[ "$(code /healthz)" == 200 ]] && ok "/healthz 200" || fail "/healthz"
[[ "$(code /login)" == 200 ]] && ok "Anmeldeseite 200" || fail "Anmeldeseite $(code /login)"
if (( START_ONLY )); then
  echo "Gestartet in $((SECONDS - T0)) s, Fehler: $FAILS"; exit $((FAILS > 0))
fi

# ---------- A ----------
if [[ "$PARTS" == *A* ]]; then
  step "A1 Rechte, Migrationen, Seiten"
  st="$($CT exec "$APP" sh -c 'id -u; grep -E "^(CapEff|NoNewPrivs):" /proc/1/status')"
  grep -qx 10001 <<< "$st" && ok "UID 10001" || fail "UID: $st"
  grep -qE 'CapEff:\s+0+$' <<< "$st" && ok "keine Capabilities" || fail "Capabilities: $st"
  grep -qE 'NoNewPrivs:\s+1' <<< "$st" && ok "no-new-privileges" || fail "NoNewPrivs: $st"
  $CT exec "$DB" psql -U kidctl -d kidctl -tAc 'select version_num from alembic_version' | grep -q . \
    && ok "Migrationen gelaufen (alembic_version gesetzt)" || fail "alembic_version leer"
  [[ "$(code /.well-known/security.txt)" == 200 ]] && ok "/.well-known/security.txt 200" || fail "security.txt"

  step "A2 Repo-Auslieferung byte-genau"
  ref() {   # SHA-256 der Referenz: entpacktes Asset (--repo) oder /srv/repo im Image
    if [[ -n "$REPO" ]]; then sha256sum < "$REPO/$1" | cut -d' ' -f1
    else $CT exec "$APP" sha256sum "/srv/repo/$1" | cut -d' ' -f1; fi
  }
  exe="$(curl -fsS "$(U /repo/windows/latest.json)" | python3 -c 'import json,sys;print(json.load(sys.stdin)["file"])')"
  for f in kidctl-repo.asc kidctl.db kidctl.db.sig deb/dists/stable/InRelease rpm/repodata/repomd.xml \
           rpm/repodata/repomd.xml.asc windows/latest.json windows/latest.json.sig "windows/$exe"; do
    got="$(curl -fsS "$(U "/repo/$f")" | sha256sum | cut -d' ' -f1)"
    [[ "$got" == "$(ref "$f")" ]] && ok "/repo/$f identisch" || fail "/repo/$f weicht ab oder fehlt"
  done

  step "A3 Versionserkennung, Fingerabdruck"
  rver="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' <(curl -fsS "$(U /repo/windows/latest.json)"))"
  src="$($CT exec "$APP" python -c 'from app import versions as v; s=v.source(); r=v.latest(); w=v.latest_windows()
print(s.image, (s.fingerprint or "").replace(" ", ""), r and r.version, w and w.version)')"
  [[ "$src" == "True $FPR $rver $rver" ]] && ok "Server: Paketquelle Image, Linux/Windows aktuell = $rver" \
    || fail "versions.source/latest: $src (erwartet True $FPR $rver $rver)"
  curl -fsS "$(U /repo/)" | tr -d ' ' | grep -q "$FPR" && ok "/repo/ zeigt Fingerabdruck" || fail "/repo/ ohne Fingerabdruck"
fi

# ---------- B ----------
if [[ "$PARTS" == *B* ]]; then
  URL=http://127.0.0.1:8000/repo
  kid() {   # kid <Name> <Image> <Befehle>: Kinderrechner-Container im Smoke-Netz (Internet für die Distro-Spiegel)
    local name="$1" img="$2" t=$SECONDS out
    if out="$($CT run --rm --network "$NET" -e "URL=$URL" -e "FPR=$FPR" "$img" bash -euo pipefail -c "$3" 2>&1)"; then
      ok "$name ($((SECONDS - t)) s): $(tail -n1 <<< "$out")"
    else
      fail "$name"; tail -n 25 <<< "$out" >&2
    fi
  }
  client='curl -fsS "$URL/kidctl-repo-client.sh" -o /c.sh
    if bash /c.sh "$URL" 0000000000000000000000000000000000000000 --apply >/tmp/w 2>&1; then echo "falscher Fingerabdruck angenommen"; exit 1; fi
    grep -q "Fingerabdruck passt nicht" /tmp/w
    bash /c.sh "$URL" "$FPR" --apply >/tmp/c 2>&1 || { cat /tmp/c; exit 1; }'
  for d in $DISTROS; do
    case "$d" in
      arch) step "B1 Arch"; kid "archlinux: pacman -Sy, -Sw kidctl (Signatur), falscher Fingerabdruck abgelehnt" \
        docker.io/library/archlinux:latest "pacman-key --init >/dev/null 2>&1   # im Container-Image leer, auf Arch-Systemen da
        $client
        pacman -Swdd --noconfirm kidctl kidctl-plasma >/tmp/p 2>&1 || { cat /tmp/p; exit 1; }
        grep -qi 'checking package integrity\|Paketintegrität' /tmp/p
        ls /var/cache/pacman/pkg/kidctl-[0-9]*.pkg.tar.zst" ;;
      ubuntu|debian)
        img=docker.io/library/ubuntu:24.04; [[ "$d" == debian ]] && img=docker.io/library/debian:12
        step "B2 $img"; kid "$img: apt-get update (InRelease), apt-get download kidctl" "$img" "
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq && apt-get install -y -qq --no-install-recommends curl gpg ca-certificates >/dev/null
        $client
        grep -q '127.0.0.1:8000/repo/deb stable InRelease' /tmp/c
        ! grep -qiE '^(W|E):.*kidctl' /tmp/c
        cd /tmp && apt-get download -q kidctl kidctl-plasma >/dev/null && ls /tmp/kidctl_*.deb" ;;
      fedora) step "B3 Fedora"; kid "fedora: dnf makecache (repo_gpgcheck), dnf download, rpm -K" \
        registry.fedoraproject.org/fedora:latest "
        command -v gpg >/dev/null || dnf -y -q install gnupg2 >/dev/null
        $client
        cd /tmp && dnf -y -q download --repo=kidctl kidctl kidctl-plasma >/dev/null
        rpm -K /tmp/kidctl-[0-9]*.rpm | tee /tmp/k; grep -q 'signatures OK' /tmp/k" ;;
      tumbleweed) step "B3 Tumbleweed"; kid "opensuse/tumbleweed: zypper refresh (repo_gpgcheck), zypper download, rpm -K" \
        registry.opensuse.org/opensuse/tumbleweed:latest "
        zypper -n -q install -y curl gpg2 gawk findutils >/dev/null   # im Container-Image fehlen awk/find
        $client
        zypper -n download kidctl kidctl-plasma >/dev/null
        f=\$(find /var/cache/zypp/packages/kidctl -name 'kidctl-[0-9]*.rpm' | head -n1)
        rpm -K \"\$f\" | tee /tmp/k; grep -q 'signatures OK' /tmp/k" ;;
      windows) step "B4 Windows-Updateprüfung (Updater des Agenten)"
        if out="$(python3 -I - "$ROOT" "http://127.0.0.1:$PORT" "$UPDATE_KEY" "$WORK/win" 2>"$WORK/win.log" <<'PY'
import sys, urllib.request
from pathlib import Path
root, base, keyfile, work = sys.argv[1:5]
sys.path[:0] = [f"{root}/agent", f"{root}/common"]
from kidctl_agent import store
from kidctl_agent.win import update as upd
store.STATE_DIR = Path(work); upd.UPDATE_DIR = Path(work) / "updates"
upd.public_key = lambda: bytes.fromhex(Path(keyfile).read_text().strip())
upd.__version__ = "0.0.1"   # Agent gilt als veraltet → Update wird geladen und geprüft
def opener(url, timeout):
    return urllib.request.urlopen(url, timeout=timeout)
u = upd.Updater({"server_url": base, "insecure_http": True}, opener=opener)
state, detail = u.run(force=True)
assert state == "running", (state, detail)
print("gültig:", detail, ", Installer geprüft:", sorted(p.name for p in upd.UPDATE_DIR.iterdir()))
class Flip:   # ein Byte in latest.json verändert
    def __init__(self, r): self.r = r
    def __enter__(self): return self
    def __exit__(self, *a): self.r.close()
    def read(self, n):
        d = bytearray(self.r.read(n)); d[10] ^= 1; return bytes(d)
def bad(url, timeout):
    r = urllib.request.urlopen(url, timeout=timeout)
    return Flip(r) if url.endswith("latest.json") else r
state, detail = upd.Updater({"server_url": base, "insecure_http": True}, opener=bad).run(force=True)
assert state == "failed" and "Signatur" in detail, (state, detail)
print("verändertes Byte abgelehnt:", detail)
PY
)"; then ok "$(tr '\n' ' ' <<< "$out")"; else fail "Windows-Updateprüfung"; echo "$out" >&2; cat "$WORK/win.log" >&2; fi ;;
      *) fail "unbekannte Distribution $d" ;;
    esac
  done
fi

# ---------- C ----------
if [[ "$PARTS" == *C* ]]; then
  step "C1 Eigenes Repo in ./data/repo hat Vorrang"
  G="$WORK/gnupg"; mkdir -m 700 "$G"
  gpg --homedir "$G" --batch --quiet --pinentry-mode loopback --passphrase "" \
    --quick-gen-key "kidctl Smoke eigenes Repo <own@example.invalid>" ed25519 sign 1d 2>/dev/null
  OWN="$(gpg --homedir "$G" --with-colons --list-keys 2>/dev/null | awk -F: '/^fpr:/ {print $10; exit}')"
  gpg --homedir "$G" --armor --export "$OWN" > "$DATA/repo/kidctl-repo.asc"
  [[ "$(curl -fsS "$(U /repo/kidctl-repo.asc)" | sha256sum)" == "$(sha256sum < "$DATA/repo/kidctl-repo.asc")" ]] \
    && ok "/repo/kidctl-repo.asc = eigener Schlüssel (ohne Neustart)" || fail "eigenes Repo nicht ausgeliefert"
  page="$(curl -fsS "$(U /repo/)" | tr -d ' ')"
  grep -q "$OWN" <<< "$page" && ! grep -q "$FPR" <<< "$page" && ok "/repo/ zeigt eigenen Fingerabdruck $OWN" \
    || fail "/repo/ zeigt nicht den eigenen Fingerabdruck"
  [[ "$(code /repo/windows/latest.json)" == 404 ]] && ok "Image-Repo nicht mehr ausgeliefert (latest.json 404)" \
    || fail "Image-Repo trotz eigenem Repo ausgeliefert"
  rm -f "$DATA/repo/kidctl-repo.asc"
  curl -fsS "$(U /repo/)" | tr -d ' ' | grep -q "$FPR" && ok "eigenes Repo entfernt → wieder Image-Repo" \
    || fail "nach Entfernen nicht zurück auf Image-Repo"

  if [[ -n "$OLD" ]]; then
    step "C2 Upgrade-Pfad: neues Image auf der DB des Vorgängers"
    NEWVER="$(appver)"
    out="$($CT exec -e KIDCTL_BOOTSTRAP_USER=smoke -e KIDCTL_BOOTSTRAP_PASSWORD=smoke-passwort-123 "$APP" \
      python -m app.cli create-parent 2>&1 || true)"
    grep -q "existiert bereits" <<< "$out" && ok "Eltern-Account aus $OLDVER erhalten" || fail "Daten weg: $out"
    newest="$(printf '%s\n%s\n' "$OLDVER" "$NEWVER" | sort -V | tail -n1)"
    [[ "$NEWVER" != "$OLDVER" && "$newest" == "$NEWVER" ]] && ok "Version $OLDVER → $NEWVER" \
      || fail "Version nicht gestiegen: $OLDVER → $NEWVER"
  else
    echo "  (C2 übersprungen: kein --old-image)"
  fi
fi

size="$($CT image inspect -f '{{.Size}}' "$IMAGE" 2>/dev/null || echo 0)"
echo "== Ergebnis: $IMAGE, Teile $PARTS${PLATFORM:+, $PLATFORM}, Image $((size / 1000000)) MB (entpackt), $((SECONDS - T0)) s, Fehler: $FAILS"
exit $((FAILS > 0))
