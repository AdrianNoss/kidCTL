#!/usr/bin/env python3
"""Ergebnisse der aktiven Scans als SARIF für Code Scanning (nur mit Schreibrechten sichtbar – nie als öffentliches
Artefakt oder im Log).

    to_sarif.py zap ZAP_JSON OUT.sarif            ZAP-Bericht (zap-full-scan.py -J)
    to_sarif.py schemathesis JUNIT_XML OUT.sarif  Schemathesis-JUnit-Bericht

Web-Funde haben keine Quelltextstelle; sie werden an ``server/app/main.py`` (App-Einstieg) gehängt, URL und Methode
stehen in der Meldung. ``security-severity`` steuert die Einstufung in Code Scanning (≥ 7.0 = High).
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET  # nosec B405 – eigener, lokal erzeugter Bericht

ANCHOR = "server/app/main.py"
ZAP_RISK = {"3": ("error", "8.0"), "2": ("warning", "5.0"), "1": ("note", "3.0"), "0": ("note", "0.0")}


def _result(rule_id: str, level: str, text: str) -> dict:
    return {"ruleId": rule_id, "level": level, "message": {"text": text},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": ANCHOR},
                                                "region": {"startLine": 1}}}]}


def _sarif(tool: str, rules: dict, results: list) -> dict:
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [{"tool": {"driver": {"name": tool, "rules": list(rules.values())}}, "results": results}]}


def zap(path: str) -> dict:
    data = json.load(open(path, encoding="utf-8"))
    rules, results = {}, []
    for site in data.get("site", []):
        for alert in site.get("alerts", []):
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


def main() -> int:
    kind, src, dst = sys.argv[1:4]
    doc = {"zap": zap, "schemathesis": schemathesis}[kind](src)
    json.dump(doc, open(dst, "w", encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
