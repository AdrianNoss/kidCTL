"""Hilfsskripte des Sicherheits-Tiefenscans (.github/scan/): Ziel-Wächter, Release-Sperre, SARIF-Umwandlung."""

import json
import subprocess
from pathlib import Path

import pytest

SCAN = Path(__file__).resolve().parents[2] / ".github" / "scan"


@pytest.mark.parametrize("target,ok", [
    ("http://127.0.0.1:8000", True), ("http://localhost:8000/", True), ("http://127.0.0.1", True),
    ("https://app.kidctl.de", False), ("https://kids.nossco.de", False), ("https://dev.kidctl.de", False),
    ("http://127.0.0.1.nip.io", False), ("http://127.0.0.1@app.kidctl.de", False), ("http://localhost.evil", False),
    ("http://127.0.0.1:8000/?u=https://app.kidctl.de", False), ("https://127.0.0.1", False), ("", False),
])
def test_guard_only_allows_local_target(target, ok):
    r = subprocess.run([SCAN / "guard.sh", target], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, (target, r.stdout)


def _alerts(tmp_path, alerts, days="8"):
    f = tmp_path / "alerts.json"
    f.write_text(json.dumps(alerts))
    r = subprocess.run([SCAN / "alerts.sh", "refs/heads/main", days], capture_output=True, text=True, check=True,
                       env={"ALERTS_JSON": str(f), "PATH": "/usr/bin:/bin"})
    return tuple(int(x) for x in r.stdout.split())


def test_release_gate_counts_high_alerts(tmp_path):
    """Simulierter High-Alarm sperrt das Release (offen > 0); Medium/Low zählen nicht."""
    assert _alerts(tmp_path, []) == (0, 0)
    medium = {"rule": {"security_severity_level": "medium", "severity": "warning"}, "created_at": "2026-01-01T00:00:00Z"}
    assert _alerts(tmp_path, [medium]) == (0, 0)
    high_old = {"rule": {"security_severity_level": "high"}, "created_at": "2020-01-01T00:00:00Z"}
    critical_new = {"rule": {"security_severity_level": "critical"}, "created_at": "2999-01-01T00:00:00Z"}
    error_without_level = {"rule": {"severity": "error"}, "created_at": "2020-01-01T00:00:00Z"}
    assert _alerts(tmp_path, [medium, high_old, critical_new, error_without_level]) == (3, 1)


def test_zap_and_schemathesis_to_sarif(tmp_path):
    zap = {"site": [{"@name": "http://127.0.0.1:8000", "alerts": [
        {"pluginid": "40012", "alert": "Cross Site Scripting", "riskcode": "3",
         "instances": [{"method": "GET", "uri": "http://127.0.0.1:8000/x", "param": "q"}]},
        {"pluginid": "40024", "alert": "SQL Injection - SQLite (Time Based)", "riskcode": "3", "instances": [{}]},
        {"pluginid": "10021", "alert": "Header fehlt", "riskcode": "1", "instances": []}]}]}
    (tmp_path / "zap.json").write_text(json.dumps(zap))
    subprocess.run(["python3", SCAN / "to_sarif.py", "zap", tmp_path / "zap.json", tmp_path / "zap.sarif"], check=True)
    run = json.loads((tmp_path / "zap.sarif").read_text())["runs"][0]
    sev = {r["id"]: r["properties"]["security-severity"] for r in run["tool"]["driver"]["rules"]}
    assert sev == {"zap-40012": "8.0", "zap-10021": "3.0"}
    assert [r["level"] for r in run["results"]] == ["error", "note"]
    assert all(r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "server/app/main.py"
               for r in run["results"])

    (tmp_path / "st.xml").write_text(
        '<testsuites><testsuite><testcase name="GET /children/{child_id}">'
        '<failure message="Server error">500</failure></testcase>'
        '<testcase name="POST /x"><failure message="Undocumented HTTP status code"/></testcase>'
        '<testcase name="GET /ok"/></testsuite></testsuites>')
    subprocess.run(["python3", SCAN / "to_sarif.py", "schemathesis", tmp_path / "st.xml", tmp_path / "st.sarif"],
                   check=True)
    run = json.loads((tmp_path / "st.sarif").read_text())["runs"][0]
    assert [r["ruleId"] for r in run["results"]] == ["schemathesis-server-error", "schemathesis-check"]


def test_semgrep_and_bandit_get_security_severity(tmp_path):
    """Semgrep „error“ bei niedriger Konfidenz zählt nicht als High; unterdrückte Funde fallen weg."""
    sg = {"runs": [{"tool": {"driver": {"rules": [
        {"id": "a.eval", "defaultConfiguration": {"level": "error"}, "properties": {"tags": ["HIGH CONFIDENCE"]}},
        {"id": "a.audit", "defaultConfiguration": {"level": "error"}, "properties": {"tags": ["LOW CONFIDENCE"]}}]}},
        "results": [{"ruleId": "a.eval"}, {"ruleId": "a.audit"},
                    {"ruleId": "a.eval", "suppressions": [{"kind": "inSource"}]}]}]}
    (tmp_path / "sg.sarif").write_text(json.dumps(sg))
    subprocess.run(["python3", SCAN / "to_sarif.py", "semgrep", tmp_path / "sg.sarif", tmp_path / "o.sarif"], check=True)
    run = json.loads((tmp_path / "o.sarif").read_text())["runs"][0]
    assert {r["id"]: r["properties"]["security-severity"] for r in run["tool"]["driver"]["rules"]} == \
        {"a.eval": "7.5", "a.audit": "5.0"}
    assert len(run["results"]) == 2

    bd = {"runs": [{"tool": {"driver": {"rules": [{"id": "B602"}, {"id": "B404"}]}}, "results": [
        {"ruleId": "B602", "properties": {"issue_severity": "HIGH", "issue_confidence": "HIGH"}},
        {"ruleId": "B404", "properties": {"issue_severity": "LOW", "issue_confidence": "HIGH"}}]}]}
    (tmp_path / "bd.sarif").write_text(json.dumps(bd))
    subprocess.run(["python3", SCAN / "to_sarif.py", "bandit", tmp_path / "bd.sarif", tmp_path / "b.sarif"], check=True)
    rules = json.loads((tmp_path / "b.sarif").read_text())["runs"][0]["tool"]["driver"]["rules"]
    assert {r["id"]: r["properties"]["security-severity"] for r in rules} == {"B602": "7.5", "B404": "2.0"}
