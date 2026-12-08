#!/usr/bin/env python3
"""Ergebnisse der aktiven Scans als SARIF für Code Scanning (nur mit Schreibrechten sichtbar – nie als öffentliches
Artefakt oder im Log).

    to_sarif.py zap ZAP_JSON OUT.sarif            ZAP-Bericht (zap-full-scan.py -J)
    to_sarif.py schemathesis JUNIT_XML OUT.sarif  Schemathesis-JUnit-Bericht
    to_sarif.py semgrep IN.sarif OUT.sarif        Semgrep: Einstufung ergänzen, unterdrückte Funde entfernen
    to_sarif.py bandit IN.sarif OUT.sarif         Bandit: Einstufung aus Schwere + Konfidenz ergänzen

Semgrep CE und Bandit liefern keine ``security-severity``; ohne sie stuft GitHub nach dem SARIF-Level ein, und
Semgreps „error“ bei niedriger Konfidenz würde als „High“ zählen (Release-Sperre). Abbildung: hohe Schwere bei hoher
oder mittlerer Konfidenz → 7.5 (High), sonst abgestuft. Begründet unterdrückte Funde (``nosemgrep``) fallen weg.

Web-Funde haben keine Quelltextstelle; sie werden an ``server/app/main.py`` (App-Einstieg) gehängt, URL und Methode
stehen in der Meldung. ``security-severity`` steuert die Einstufung in Code Scanning (≥ 7.0 = High).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET  # nosec B405 – eigener, lokal erzeugter Bericht

ANCHOR = "server/app/main.py"
# ZAP-Regeln für andere Datenbanken als PostgreSQL (zeitbasierte SQL-Injection): treffen hier nie zu und schlagen
# nur bei Zeitschwankungen im Runner an. Die allgemeine Regel (40018) und PostgreSQL (40022) bleiben aktiv.
ZAP_IGNORE = {"40019": "MySQL", "40020": "Hypersonic", "40021": "Oracle", "40024": "SQLite", "40027": "MsSQL"}
ZAP_RISK = {"3": ("error", "8.0"), "2": ("warning", "5.0"), "1": ("note", "3.0"), "0": ("note", "0.0")}


def _result(rule_id: str, level: str, text: str) -> dict:
    return {"ruleId": rule_id, "level": level, "message": {"text": text},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": ANCHOR},
                                                "region": {"startLine": 1}}}]}


def _sarif(tool: str, rules: dict, results: list) -> dict:
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [{"tool": {"driver": {"name": tool, "rules": list(rules.values())}}, "results": results}]}


def zap(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rules, results = {}, []
    for site in data.get("site", []):
        for alert in site.get("alerts", []):
            if str(alert.get("pluginid")) in ZAP_IGNORE:
                continue
            rid = f"zap-{alert.get('pluginid', '0')}"
            level, sev = ZAP_RISK.get(str(alert.get("riskcode", "0")), ZAP_RISK["0"])
            rules.setdefault(rid, {"id": rid, "name": alert.get("alert", rid),
                                   "shortDescription": {"text": alert.get("alert", rid)},
                                   "properties": {"security-severity": sev, "tags": ["security", "dast"]}})
            for inst in alert.get("instances", [])[:20] or [{}]:
                where = f"{inst.get('method', '')} {inst.get('uri', site.get('@name', ''))}".strip()
                param = f" (Parameter {inst['param']})" if inst.get("param") else ""
                results.append(_result(rid, level, f"{alert.get('alert', rid)}: {where}{param}"))
    return _sarif("ZAP", rules, results)


def schemathesis(path: str) -> dict:
    root = ET.parse(path).getroot()  # nosec B314 – eigener, lokal erzeugter Bericht
    rules, results = {}, []
    for case in root.iter("testcase"):
        for fail in [*case.findall("failure"), *case.findall("error")]:
            msg = (fail.get("message") or fail.text or "").strip()
            server_error = "Server error" in msg or "500" in msg
            rid = "schemathesis-server-error" if server_error else "schemathesis-check"
            rules.setdefault(rid, {"id": rid, "name": rid, "shortDescription": {"text": rid},
                                   "properties": {"security-severity": "5.0" if server_error else "2.0",
                                                  "tags": ["security", "api-fuzzing"]}})
            first = msg.splitlines()[0][:300] if msg else "Check fehlgeschlagen"
            results.append(_result(rid, "warning" if server_error else "note", f"{case.get('name')}: {first}"))
    return _sarif("Schemathesis", rules, results)


def _confidence(tags) -> str:
    for t in tags or []:
        if t.endswith(" CONFIDENCE"):
            return t.split()[0]
    return "LOW"


def _score(severity: str, confidence: str) -> float:
    """Schwere HIGH/MEDIUM/LOW × Konfidenz → security-severity (≥ 7.0 = High in Code Scanning)."""
    sure = confidence in ("HIGH", "MEDIUM")
    return {"HIGH": 7.5 if sure else 5.0, "MEDIUM": 5.0 if sure else 3.0}.get(severity, 2.0)


def semgrep(path: str) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    level_to_sev = {"error": "HIGH", "warning": "MEDIUM"}
    for run in doc["runs"]:
        for rule in run["tool"]["driver"].get("rules", []):
            props = rule.setdefault("properties", {})
            sev = level_to_sev.get(rule.get("defaultConfiguration", {}).get("level", "note"), "LOW")
            props["security-severity"] = str(_score(sev, _confidence(props.get("tags"))))
        run["results"] = [r for r in run.get("results", []) if not r.get("suppressions")]
    return doc


def bandit(path: str) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    for run in doc["runs"]:
        run["results"] = [r for r in run.get("results", []) if not r.get("suppressions")]
        worst: dict[str, float] = {}
        for r in run["results"]:
            p = r.get("properties", {})
            score = _score(p.get("issue_severity", "LOW"), p.get("issue_confidence", "LOW"))
            worst[r["ruleId"]] = max(worst.get(r["ruleId"], 0.0), score)
        for rule in run["tool"]["driver"].get("rules", []):
            rule.setdefault("properties", {})["security-severity"] = str(worst.get(rule["id"], 2.0))
    return doc


def main() -> int:
    kind, src, dst = sys.argv[1:4]
    doc = {"zap": zap, "schemathesis": schemathesis, "semgrep": semgrep, "bandit": bandit}[kind](src)
    Path(dst).write_text(json.dumps(doc), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
