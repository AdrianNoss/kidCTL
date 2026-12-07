#!/usr/bin/env bash
# Wegwerf-Instanz für aktive Scans (security-deep.yml): Server-Image wie `docker compose build`, PostgreSQL 17,
# beide nur auf 127.0.0.1 des Runners. Eltern-Account „mama“ mit festem TOTP-Secret, Demo-Daten (dev/demo_seed.py,
# Agenten bleiben verbunden), Anmeldung → Sitzungs-Cookie in $OUT/cookie, OpenAPI-Schema in $OUT/openapi.json.
# Alle Schlüssel werden je Lauf neu erzeugt und verfallen mit dem Runner. Ausgaben knapp (öffentliches Log).
set -euo pipefail
OUT="${RUNNER_TEMP:?}/scan"
PY="${SCAN_PYTHON:-python3}"
PORT="${SCAN_PORT:-8000}"   # Workflow: 8000 (TARGET); lokal ggf. anderer Port
mkdir -p "$OUT"
TOTP_SECRET="KIDCTLSCANKIDCTLSCANKIDCTLSCAN23"   # nur für diese Wegwerf-Instanz
PW=$(openssl rand -hex 16)
MK=$(python3 -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('='))")

docker build -q -t kidctl-scan -f server/Dockerfile . > /dev/null
docker network create kidctl-scan > /dev/null
docker run -d --name kidctl-scan-db --network kidctl-scan -p 127.0.0.1:55433:5432 \
  -e POSTGRES_USER=kidctl -e POSTGRES_DB=kidctl_scan -e POSTGRES_PASSWORD="$PW" postgres:17 > /dev/null
for _ in $(seq 60); do
  docker exec kidctl-scan-db psql -U kidctl -d kidctl_scan -qtc "select 1" > /dev/null 2>&1 && break
  sleep 2
done
sleep 3   # Init-Neustart von PostgreSQL abwarten

docker run -d --name kidctl-scan-app --network kidctl-scan -p 127.0.0.1:${PORT}:8000 \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -e DATABASE_URL="postgresql+psycopg://kidctl:${PW}@kidctl-scan-db:5432/kidctl_scan" \
  -e SECRET_KEY="$(openssl rand -hex 32)" -e KIDCTL_MASTER_KEY="$MK" \
  -e BASE_URL=http://127.0.0.1:${PORT} -e COOKIE_SECURE=0 -e UPDATE_CHECK=0 kidctl-scan > /dev/null
for i in $(seq 90); do
  curl -fsS http://127.0.0.1:${PORT}/healthz > /dev/null 2>&1 && break
  [ "$i" = 90 ] && { echo "::error::Wegwerf-Instanz startet nicht"; docker logs --tail 30 kidctl-scan-app; exit 1; }
  sleep 2
done

docker exec -e KIDCTL_BOOTSTRAP_USER=mama -e KIDCTL_BOOTSTRAP_PASSWORD=demo-passwort-lang kidctl-scan-app \
  python -m app.cli create-parent > /dev/null
docker exec kidctl-scan-db psql -U kidctl -d kidctl_scan -qc \
  "UPDATE parent SET totp_secret = '${TOTP_SECRET}' WHERE username = 'mama'" > /dev/null

# Demo-Daten; der Prozess hält die Agenten bis zum Ende des Jobs verbunden
PYTHONUNBUFFERED=1 nohup "$PY" -u dev/demo_seed.py --url http://127.0.0.1:${PORT} --lang de --secret "$TOTP_SECRET" \
  --database-url "postgresql+psycopg://kidctl:${PW}@127.0.0.1:55433/kidctl_scan" > "$OUT/seed.log" 2>&1 &
for i in $(seq 300); do
  grep -q "Demo-Daten angelegt" "$OUT/seed.log" && break
  [ "$i" = 300 ] && { echo "::error::Demo-Daten nicht angelegt"; tail -5 "$OUT/seed.log"; exit 1; }
  sleep 2
done

"$PY" .github/scan/login.py http://127.0.0.1:${PORT} mama demo-passwort-lang "$TOTP_SECRET" > "$OUT/cookie"
docker exec kidctl-scan-app python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" \
  > "$OUT/openapi.json"
echo "Wegwerf-Instanz bereit (127.0.0.1:${PORT})."
