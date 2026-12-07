#!/usr/bin/env bash
# Offene Code-Scanning-Alarme ab „High“ für einen Ref zählen (Release-Sperre in release.yml, Abschluss von
# security-deep.yml). Gibt nur Zahlen aus, nie Inhalte (öffentliches Log).
#   alerts.sh REF [TAGE]   → „<offen> <davon neu in den letzten TAGE Tagen>“
# Braucht GH_TOKEN mit security-events: read. ALERTS_JSON=<datei> ersetzt den API-Abruf (Test).
set -euo pipefail
ref="${1:?Ref fehlt}"
days="${2:-8}"
if [ -n "${ALERTS_JSON:-}" ]; then
  data=$(cat "$ALERTS_JSON")
else
  data=$(gh api --paginate "repos/${GITHUB_REPOSITORY:?}/code-scanning/alerts?state=open&ref=${ref}&per_page=100" \
           | jq -s 'add // []')
fi
since=$(date -u -d "-${days} days" +%Y-%m-%dT%H:%M:%SZ)
echo "$data" | jq -r --arg since "$since" '
  [ .[] | select((.rule.security_severity_level // "") as $s | $s == "high" or $s == "critical"
                 or ((.rule.security_severity_level // "") == "" and .rule.severity == "error")) ] as $hi
  | "\($hi | length) \([ $hi[] | select(.created_at >= $since) ] | length)"'
