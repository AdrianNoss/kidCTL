# Semgrep für den Tiefenscan (security-deep.yml, Job semgrep). Wird nicht gebaut: der Job startet das Image aus der
# FROM-Zeile direkt. Liegt hier, damit Dependabot Version und Digest aktuell hält. Als Container statt per pip, weil
# semgrep eigene Abhängigkeiten festschreibt (z. B. mcp), die sonst in scan.txt landen und Alarme auslösen.
FROM semgrep/semgrep:1.188.0@sha256:6b9720fe4840fd9469f9189ce61a8cfa5ff6200c786e7ef5a822c3ec58f880c8
USER 65534
HEALTHCHECK NONE
