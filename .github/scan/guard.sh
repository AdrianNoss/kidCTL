#!/usr/bin/env bash
# Aktive Scans nur gegen die Wegwerf-Instanz im Runner: Ziel muss http://127.0.0.1 bzw. http://localhost sein.
# Alles andere (app.kidctl.de, kids.nossco.de, dev.kidctl.de, IPs, Weiterleitungs-Tricks) → Abbruch.
set -euo pipefail
target="${1:-}"
if [[ ! "$target" =~ ^http://(127\.0\.0\.1|localhost)(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]]; then
  echo "::error::Aktiver Scan abgebrochen: Ziel ist nicht die lokale Wegwerf-Instanz (nur http://127.0.0.1 oder http://localhost)."
  exit 1
fi
echo "Ziel ist lokal – ok."
