#!/usr/bin/env bash
# Wiederherstellungstest: Dump → Wegwerf-Instanz → Anmeldung + Entschlüsselung. Läuft lokal (podman oder docker) und
# monatlich in .github/workflows/restore-test.yml. Nur synthetische Daten und je Lauf neu erzeugte Schlüssel – nie
# Daten oder Schlüssel einer echten Instanz.
#
#   dev/restore-test.sh <IMAGE> [--break truncate|flip|empty|key]
#
#   1. Instanz A: Demo-Daten (dev/demo_seed.py), Server anhalten, Backup mit `app.cli backup` wie im Betrieb
#   2. Datenbank A löschen; Dump in eine leere Datenbank zurückspielen (pg_restore wie in docs/backup.de.md)
#   3. Klartext aller Tabellen vor dem Dump = nach dem Zurückspielen (dev/restore_check.py)
#   4. Instanz B startet darauf, Anmeldung mit Passwort + Authenticator, Namen und Chat lesbar
#   5. Selbsttest: beschädigte Dumps und ein falscher Hauptschlüssel müssen durchfallen
#
#   --break X   nur zum Vorführen: Schritt 2–4 mit beschädigtem Dump bzw. falschem Schlüssel → der Lauf schlägt fehl
#
# Container-Werkzeug: $CONTAINER, sonst docker, sonst podman. Im Fehlerfall nur kurze Meldungen (öffentliches Log).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export LC_ALL=C
usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
IMAGE=""; BREAK=""
while (($#)); do
  case "$1" in
    --break) BREAK="${2:-}"; [[ "$BREAK" =~ ^(truncate|flip|empty|key)$ ]] || usage; shift ;;
    -*) usage ;;
    *) [[ -z "$IMAGE" ]] || usage; IMAGE="$1" ;;
  esac
  shift
done
[[ -n "$IMAGE" ]] || usage
CT="${CONTAINER:-}"
[[ -n "$CT" ]] || { command -v docker >/dev/null && CT=docker || CT=podman; }

ID="kidctl-restore-$$"; DB_A="$ID-db-a"; DB_B="$ID-db-b"; APP="$ID-app"
WORK="$(mktemp -d)"
step() { echo "== $* ($SECONDS s)"; }
die() { echo "FEHLER: $*" >&2; exit 1; }
# shellcheck disable=SC2329  # Aufruf per trap
cleanup() {
  # Nacheinander: podman entfernt die Datenbank nicht, solange die App an ihrem Netz hängt; -v: anonymes Volume
  for c in "$APP" "$DB_A" "$DB_B"; do $CT rm -f -v "$c" >/dev/null 2>&1 || true; done
  if [[ "$CT" == podman ]]; then podman unshare rm -rf "$WORK" || true; else sudo -n rm -rf "$WORK" 2>/dev/null || rm -rf "$WORK" || true; fi
}
trap cleanup EXIT
mkdir "$WORK/data"; chmod 0777 "$WORK/data"

new_key() { python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("="))'; }
PGPASS="$(new_key)"; SECRET="$(new_key)"; MASTER="$(new_key)"
export TOTP_SECRET="KIDCTLRESTOREKIDCTLRESTOREKIDCTL"   # nur für diese Wegwerf-Instanz

start_db() {   # start_db <Name>
  $CT run -d --name "$1" -e POSTGRES_USER=kidctl -e POSTGRES_DB=kidctl -e "POSTGRES_PASSWORD=$PGPASS" \
    docker.io/library/postgres:17 >/dev/null
  # über TCP fragen: der Init-Server von PostgreSQL lauscht nur auf dem Socket
  for _ in $(seq 60); do $CT exec "$1" pg_isready -q -h 127.0.0.1 -U kidctl && return 0; sleep 1; done
  die "Datenbank startet nicht"
}
app() {   # app <DB-Container> <Datenbank> <Hauptschlüssel> <run-Optionen …> -- <Befehl …>
  local net="$1" db="$2" key="$3" opts=(); shift 3
  while [[ "$1" != -- ]]; do opts+=("$1"); shift; done; shift
  $CT run "${opts[@]}" --network "container:$net" --cap-drop ALL --security-opt no-new-privileges \
    -v "$WORK/data:/data" -v "$ROOT/dev:/restore/dev:ro" -v "$ROOT/.github/scan:/restore/.github/scan:ro" \
    -e "DATABASE_URL=postgresql+psycopg://kidctl:$PGPASS@127.0.0.1:5432/$db" -e "SECRET_KEY=$SECRET" \
    -e "KIDCTL_MASTER_KEY=$key" -e BASE_URL=http://127.0.0.1:8000 -e COOKIE_SECURE=0 -e UPDATE_CHECK=0 \
    -e TOTP_SECRET "$IMAGE" "$@"
}
serve() {   # serve <DB-Container> <Datenbank> <Hauptschlüssel>
  app "$1" "$2" "$3" -d --name "$APP" -- uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-server-header >/dev/null
  for _ in $(seq 90); do
    $CT exec "$APP" python -c 'import httpx; httpx.get("http://127.0.0.1:8000/healthz").raise_for_status()' \
      >/dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}
damage() {   # damage <Art> <Ziel>: beschädigte Kopie des Dumps
  local size; size="$(stat -c %s "$WORK/dump")"
  case "$1" in
    truncate) head -c $((size / 2)) "$WORK/dump" > "$2" ;;
    flip) cp "$WORK/dump" "$2"; head -c 64 /dev/urandom | dd of="$2" bs=1 seek=$((size / 2)) conv=notrunc status=none ;;
    empty) : > "$2" ;;
    key|row) cp "$WORK/dump" "$2" ;;   # Dump heil: falscher Schlüssel bzw. eine Zeile fehlt danach
  esac
}
restore() {   # restore <Datenbank> <Dump> <Hauptschlüssel> [SQL danach]: zurückspielen und Klartext vergleichen
  $CT exec -i "$DB_B" pg_restore --clean --if-exists -U kidctl -d "$1" < "$2" > "$WORK/$1.log" 2>&1 \
    || { echo "pg_restore scheitert"; return 1; }
  [[ -z "${4:-}" ]] || $CT exec "$DB_B" psql -U kidctl -d "$1" -qc "$4" >> "$WORK/$1.log" 2>&1 || return 1
  app "$DB_B" "$1" "$3" --rm -- python /restore/dev/restore_check.py fingerprint > "$WORK/$1.json" 2>> "$WORK/$1.log" \
    || { echo "Daten nicht lesbar"; return 1; }
  cmp -s "$WORK/before.json" "$WORK/$1.json" || { echo "Daten weichen vom Original ab"; return 1; }
}

step "Instanz A mit synthetischen Daten"
start_db "$DB_A"
serve "$DB_A" kidctl "$MASTER" || die "Instanz A startet nicht"
$CT exec -e KIDCTL_BOOTSTRAP_USER=mama -e KIDCTL_BOOTSTRAP_PASSWORD=demo-passwort-lang "$APP" \
  python -m app.cli create-parent >/dev/null
$CT exec "$DB_A" psql -U kidctl -d kidctl -qc \
  "UPDATE parent SET totp_secret = '$TOTP_SECRET' WHERE username = 'mama'" >/dev/null
$CT exec "$APP" python /restore/dev/restore_check.py seed || die "Demo-Daten nicht angelegt"
$CT rm -f "$APP" >/dev/null

step "Backup (app.cli backup) und Prüfsummen des Klartexts"
app "$DB_A" kidctl "$MASTER" --rm -- python -m app.cli backup >/dev/null || die "Backup scheitert"
app "$DB_A" kidctl "$MASTER" --rm -- sh -c 'cat /data/backups/kidctl-*.dump' > "$WORK/dump"
app "$DB_A" kidctl "$MASTER" --rm -- python /restore/dev/restore_check.py fingerprint > "$WORK/before.json" \
  || die "Klartext vor dem Dump nicht lesbar"
$CT rm -f -v "$DB_A" >/dev/null

step "Zurückspielen in eine leere Datenbank${BREAK:+ (absichtlich beschädigt: $BREAK)}"
start_db "$DB_B"
DUMP="$WORK/dump"; KEY="$MASTER"
if [[ -n "$BREAK" ]]; then
  damage "$BREAK" "$WORK/broken"; DUMP="$WORK/broken"
  [[ "$BREAK" != key ]] || KEY="$(new_key)"
fi
why="$(restore kidctl "$DUMP" "$KEY")" || die "Wiederherstellung: $why"
python3 - "$WORK/before.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print(f"  ok    {sum(n for n, _ in d['tables'].values())} Zeilen in {len(d['tables'])} Tabellen gleich, "
      f"{d['decrypted']} verschlüsselte Felder entschlüsselt")
PY

step "Instanz B: Anmeldung und lesbare Seiten"
serve "$DB_B" kidctl "$KEY" || die "Instanz B startet nicht"
$CT exec "$APP" python /restore/dev/restore_check.py login || die "Anmeldung bzw. Seiten nach der Wiederherstellung"
echo "  ok    Anmeldung mit Passwort und Authenticator, Namen und Chat lesbar"
$CT rm -f "$APP" >/dev/null

step "Selbsttest: das hier muss durchfallen"
pids=()
for kind in truncate flip empty key row; do
  $CT exec "$DB_B" createdb -U kidctl "t_$kind"
  damage "$kind" "$WORK/dump-$kind"
  (
    k="$MASTER"; [[ "$kind" != key ]] || k="$(new_key)"
    sql=""; [[ "$kind" != row ]] || sql="delete from message where id = (select min(id) from message)"
    if why="$(restore "t_$kind" "$WORK/dump-$kind" "$k" "$sql")"; then echo "FEHLER: $kind nicht erkannt" >&2; exit 1; fi
    echo "  ok    $kind erkannt: $why"
  ) & pids+=($!)
done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=1; done
((bad == 0)) || die "Selbsttest: ein Schaden blieb unbemerkt"
echo "== Wiederherstellungstest bestanden ($SECONDS s)"
