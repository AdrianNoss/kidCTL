"""Bedrohungsmodell „Server übernommen“ (spec.md, Threat Model): Wer den Server kontrolliert, bestimmt die Regeln –
aber er führt auf dem Kinderrechner nichts aus.

Die Nachrichten Server -> Agent werden aus dem Protokollschema erzeugt: Jedes freie Textfeld bekommt Schadtext, jedes
Feld mit festem Format muss ihn ablehnen. Neue Policy-Felder sind damit automatisch dabei. Danach läuft die Policy
durch den echten Abgleich des Linux- und des Windows-Agenten; Befehle nehmen Attrappen entgegen. Geprüft wird:
kein Schadtext in einem Befehl, dessen Eingabe oder der Resolver-Konfiguration, kein echter Prozess, kein
Schreibzugriff außerhalb der eigenen Ordner.
"""

import asyncio
import base64
import hashlib
import json
import os
import pwd
import subprocess
import sys
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from kidctl_common import ed25519
from kidctl_common import protocol as p

from kidctl_agent import agent as linux_agent
from kidctl_agent import selfupdate, store
from kidctl_agent.logind import SessionInfo
from kidctl_agent.usersession import UserSession
from kidctl_agent.win import acl, api
from kidctl_agent.win import update as upd
from kidctl_agent.win.dnsfilter import WinDnsFilter

MARK = "PWN"   # groß geschrieben: nie Teil einer gültigen Domain
PAYLOADS = [
    f"$(touch {MARK});`id`|{MARK}&\n{MARK}",          # Shell
    f"--eval=%(touch {MARK})",                        # Option eines Programms
    f"'@\n{MARK}; Start-Process calc\n@'",            # PowerShell-Here-String
    f'x.com." always_nxdomain\n  include: "/{MARK}',  # Unbound
    f"53 accept }}\nadd rule {MARK}",                 # nftables
    f"../../../{MARK}",                               # Pfad
    f"exe:--eval=%(touch {MARK})",
    f"exe:/usr/bin/{MARK};id",
    f"exe:C:\\Users\\lisa\\..\\..\\{MARK}\" & calc",
    f"exe:C:\\{MARK}\" & calc\\spiel.exe",             # im Ordner: davon leitet Windows Freigaben ab
    f"domain:x.com.\"\n  include: \"/{MARK}",
    f"{{0.__class__}}%s{MARK}",                       # Format-Zeichenketten
]
SCHEMA = p.server_message_adapter.json_schema()
VALID = {"date": "2027-01-01", "time": "12:00:00", "date-time": "2027-01-01T12:00:00Z"}
# Felder mit festem Format: ein gültiger Wert je Muster (neues Muster -> hier ergänzen)
VALID_PATTERN = {p.USERNAME_PATTERN: "kind", r"^[a-z0-9][a-z0-9-]{0,63}$": "liste",
                 p.Relocate.model_json_schema()["properties"]["server_url"]["pattern"]: "https://neu.example"}


def tainted(text: str) -> bool:
    """Schadtext enthalten? Ohne Groß/klein: Windows-Pfade normalisiert der Agent auf Kleinbuchstaben."""
    return MARK.lower() in text.lower()


def fill(schema: dict, payload: str, path: str, free: list[str], strict: list[str]):
    """Wert zum JSON-Schema; ``free``/``strict`` sammeln die Textfelder ohne bzw. mit festem Muster."""
    if "$ref" in schema:
        return fill(SCHEMA["$defs"][schema["$ref"].rsplit("/", 1)[1]], payload, path, free, strict)
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    if "anyOf" in schema:
        return fill(next(s for s in schema["anyOf"] if s.get("type") != "null"), payload, path, free, strict)
    kind = schema.get("type")
    if kind == "object" and "properties" in schema:
        return {k: fill(s, payload, f"{path}.{k}", free, strict) for k, s in schema["properties"].items()}
    if "patternProperties" in schema:   # dict mit festem Muster für die Schlüssel
        (pattern, value), = schema["patternProperties"].items()
        strict.append(path + "{}")
        return {VALID_PATTERN[pattern]: fill(value, payload, path + "{}", free, strict)}
    if kind == "object":
        key = fill(schema.get("propertyNames", {"type": "string"}), payload, path + "{}", free, strict)
        return {key: fill(schema["additionalProperties"], payload, path + "{}", free, strict)}
    if kind == "array":
        return [fill(schema["items"], payload, path + "[]", free, strict)]
    if kind == "string":
        if "format" in schema:
            return VALID[schema["format"]]
        if "pattern" in schema:
            strict.append(path)
            return VALID_PATTERN[schema["pattern"]]
        free.append(path)
        return payload[:schema.get("maxLength", 10_000)]
    if kind == "boolean":
        return True
    if kind in ("integer", "number"):
        return max(1, schema.get("minimum", 1))
    raise AssertionError(f"{path}: Schema nicht behandelt: {schema}")


def message(name: str, payload: str) -> tuple[dict, list[str], list[str]]:
    free, strict = [], []
    return fill(SCHEMA["$defs"][name], payload, name, free, strict), free, strict


def evil_policy(payload: str, user: str, web_mode: str) -> p.Policy:
    raw, free, _ = message("Policy", payload)
    assert {"Policy.children[].allowed_programs[]", "Policy.children[].web.deny[]"} <= set(free)
    raw.update(users={user: 1}, timezone="Europe/Berlin", paused=False)
    child = raw["children"][0]
    child["program_mode"] = "enforce"
    child["allowed_programs"] = PAYLOADS   # Schlüssel mit und ohne Präfix zugleich
    child["temp_grants"] = [{"key": k, "day": d} for k in PAYLOADS for d in ("2027-01-01",)]
    child["web"].update(mode=web_mode, allow=PAYLOADS + ["ok.example"], deny=PAYLOADS + ["bad.example"])
    child["rules"] = [{**child["rules"][0], "weekday": d, "quota_minutes": 60} for d in range(7)]
    child.update(locked=False, trust_mode=False)
    return p.server_message_adapter.validate_python(raw)


# ---------- Beobachter ----------

class Recorder:
    """Nimmt Befehle entgegen (``run(*cmd)``, ``run([cmd])``, ``Popen([cmd])``), führt nichts aus."""

    def __init__(self):
        self.calls: list[tuple[list[str], str]] = []

    def __call__(self, *cmd, input=None, **_kw):
        argv = list(cmd[0]) if len(cmd) == 1 and isinstance(cmd[0], (list, tuple)) else list(cmd)
        self.calls.append(([str(a) for a in argv], str(input or "")))
        text = "" if _kw.get("text") or input is not None else b""
        return SimpleNamespace(args=argv, returncode=0, stdout=text, stderr=text, poll=lambda: None,
                               terminate=lambda: None, wait=lambda *_: 0)

    def assert_clean(self):
        assert self.calls, "kein Befehl aufgezeichnet – der Test prüft nichts"
        for argv, stdin in self.calls:
            assert not tainted(" ".join(argv)) and not tainted(stdin), argv


_watch: dict = {"on": False, "events": []}


def _audit(event: str, args: tuple) -> None:
    if not _watch["on"]:
        return
    if event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"):
        _watch["events"].append((event, str(args[0])))
    elif event == "open" and isinstance(args[0], (str, bytes)) and isinstance(args[2], int) \
            and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
        _watch["events"].append(("write", os.fsdecode(args[0])))


sys.addaudithook(_audit)   # nicht entfernbar, aber nur innerhalb von ``watched`` aktiv


@pytest.fixture
def watched(tmp_path):
    """Während des Tests: kein echter Prozess, Schreiben nur unter ``tmp_path``."""
    _watch.update(on=True, events=[])
    try:
        yield
    finally:
        _watch["on"] = False
    bad = [(e, a) for e, a in _watch["events"]
           if e != "write" or not (os.path.abspath(a).startswith(str(tmp_path)) or a == os.devnull
                                   or "__pycache__" in a)]
    assert not bad, bad


# ---------- Protokoll ----------

@pytest.mark.parametrize("payload", PAYLOADS)
def test_fields_with_fixed_format_reject_payload(payload):
    """Werte, die der Agent in Pfade, Adressen oder PAM-Listen übernimmt, haben ein festes Muster."""
    _, _, strict = message("Policy", payload)
    assert set(strict) == {"Policy.users{}", "Policy.paused_users[]", "Policy.children[].web.lists[].id"}
    for make in (lambda: p.Policy(version="v", timezone="Europe/Berlin", users={payload: 1}, children=[]),
                 lambda: p.Policy(version="v", timezone="Europe/Berlin", users={}, children=[], paused_users=[payload]),
                 lambda: p.BlocklistRef(id=payload), lambda: p.Relocate(server_url=payload)):
        with pytest.raises(ValidationError):
            make()


def test_update_now_carries_no_data():
    """Der Server löst das Update nur aus: Zusatzfelder kommen nicht an, der Befehl hängt nur vom Rechner ab."""
    raw = json.dumps({"type": "update_now", "package": MARK, "url": f"https://{MARK}", "command": MARK})
    msg = p.server_message_adapter.validate_json(raw)
    assert msg.model_dump() == {"type": "update_now"}


# ---------- Linux ----------

@pytest.fixture
def linux(monkeypatch, tmp_path):
    rec = Recorder()
    monkeypatch.setattr(subprocess, "run", rec)   # auch Paketverwaltung, GNOME-Suche, Update
    home = tmp_path / "home" / "kind"
    home.mkdir(parents=True)
    real = pwd.getpwnam
    entry = pwd.struct_passwd(("kind", "x", 64001, 64001, "", str(home), "/bin/sh"))   # UID ohne Prozesse
    monkeypatch.setattr(pwd, "getpwnam", lambda n: entry if n == "kind" else real(n))
    session = SessionInfo(id="1", uid=64001, user="kind", session_class="user", active=True, locked=False,
                          state="active")

    async def sent(_msg):
        return True
    shown = []

    class Desktop(UserSession):
        def _as_user(self, user, uid, *cmd):
            return ["als-user", user, *cmd]

        async def _spawn(self, cmd, capture=False):
            shown.append(cmd)
    a = linux_agent.Agent(SimpleNamespace(), Desktop(), {"server_url": "https://x", "device_id": 1, "token": "t"})
    a.conn = SimpleNamespace(connected=True, send=sent)
    a._sessions = [session]
    for part in (a.mounts, a.dns, a.usb):
        part.run = rec
    a.dns.fetch_lists = lambda refs, device: None
    a.dns.log_dir = tmp_path / "dnslog"
    a.usb.run_dir, a.usb.scan, a.usb.mountinfo = tmp_path / "run", lambda: [], lambda: ""
    return a, rec, shown


@pytest.mark.parametrize("web_mode", ["blacklist", "whitelist"])
@pytest.mark.parametrize("payload", PAYLOADS)
def test_linux_policy_executes_nothing(linux, watched, tmp_path, payload, web_mode):
    a, rec, _ = linux
    pol = evil_policy(payload, "kind", web_mode)

    async def main():
        await a.on_message(pol)
        await a.programs.refresh_base(a.app_exes(), a.policy_exes())
        await a.sync_usb()
    asyncio.run(main())
    assert MARK in store.path(store.POLICY_FILE).read_text()   # Schadtext ist angekommen
    assert a.programs.users() == {"kind"} and any(MARK in e for e in a.policy_exes())
    rec.assert_clean()
    assert any(c[0][:2] == ["nft", "-f"] for c in rec.calls)
    conf = {f.name: f.read_text() for f in (tmp_path / "run" / "dns").iterdir()}
    assert set(conf) == {"1.conf", "1.zones"} and "ok.example" in conf["1.zones"]
    assert not any(tainted(text) for text in conf.values())


@pytest.mark.parametrize("payload", PAYLOADS)
def test_linux_messages_are_only_text(linux, watched, payload):
    """Chat, Anfragen und Kindname landen als Text hinter ``--`` in notify-send, nie als Option oder Shell-Befehl."""
    a, rec, shown = linux
    a.policy = evil_policy(payload, "kind", "off")
    raw, _, _ = message("ChatMessage", payload)
    kinds = SCHEMA["$defs"]["ChatMessage"]["properties"]["kind"]["enum"]

    async def main():
        for i, kind in enumerate(kinds):
            for status in ("pending", "approved", "rejected"):
                await a.on_message(p.server_message_adapter.validate_python(
                    {**raw, "id": 10 * i + 1, "kind": kind, "status": status, "from_child": False}))
    asyncio.run(main())
    texts = [c for c in shown if MARK in " ".join(c)]
    assert texts, "keine Benachrichtigung mit Text des Servers"
    for cmd in shown:
        assert cmd[2] == "notify-send" and not tainted(" ".join(cmd[:cmd.index("--")]))
        assert len(cmd) - cmd.index("--") == 3   # genau Titel und Text
    assert not rec.calls


def test_linux_update_command_ignores_server(linux, tmp_path):
    """Paket, Quelle und Befehl stehen im Agenten bzw. in der lokalen pacman.conf – auch bei böser Policy."""
    a, _, _ = linux
    conf = tmp_path / "pacman.conf"
    conf.write_text("[kidctl]\nServer = https://kidctl.example/repo\n")

    def command():
        run = Recorder()
        return selfupdate.SelfUpdater(run=run, which=lambda n: n if n == "pacman" else None, pacman_conf=conf,
                                      work_dir=tmp_path / "w").command()
    before = command()
    a.policy = evil_policy(PAYLOADS[0], "kind", "blacklist")
    a.device["server_url"] = "https://angreifer.example"
    assert command() == before and "pacman" in before
    text = (tmp_path / "w" / "pacman.conf").read_text()
    assert "https://kidctl.example/repo" in text and "SigLevel = Required DatabaseRequired" in text


# ---------- Windows ----------

@pytest.fixture
def windows(monkeypatch, tmp_path):
    from test_windows import FakeApi
    from test_windows_web import FakeWfp

    from kidctl_agent.win import agent as wa
    from kidctl_agent.win.accounts import Accounts
    from kidctl_agent.win.desktop import WinDesktop
    from kidctl_agent.win.sessions import WinSessions

    fake, rec, started = FakeApi(), Recorder(), []
    monkeypatch.setattr(subprocess, "run", rec)
    monkeypatch.setattr(wa.Updater, "__init__", lambda self, device: setattr(self, "key", None) or None)
    monkeypatch.setattr("kidctl_agent.dnsfilter.fetch_lists", lambda *a: None)
    clock = [1000.0]
    monkeypatch.setattr(wa, "boottime", lambda: clock[0])
    acc = Accounts(fake)
    a = wa.WinAgent(WinSessions(acc, fake), WinDesktop(fake, clock=lambda: clock[0]), None, acc)

    async def nothing(*_a):
        return False
    a.tray = SimpleNamespace(send_to_user=nothing, push_states=nothing, tray_icons=lambda: {}, clients=[])
    a.langs.read = lambda sid: "de-DE"
    a.enforcer.clock = lambda: clock[0]
    a.conn = SimpleNamespace(connected=True, send=nothing)
    a.programs.procs = SimpleNamespace(snapshot=lambda: {}, read=lambda *_: None)
    a.wfp = FakeWfp()
    profile = tmp_path / "lisa"
    profile.mkdir()
    a.acl = acl.AclManager(store, run=rec, profile=lambda sid: str(profile), shared=())
    unbound = tmp_path / "unbound" / "unbound.exe"
    unbound.parent.mkdir()
    unbound.touch()
    a.dns = WinDnsFilter(str(tmp_path), run=rec, popen=rec, flush=lambda: None, interfaces=lambda: {
        "{G}": {"configured": "1", "DhcpNameServer": "192.0.2.1", "NameServer": ""}})
    a.dns.dir = tmp_path / "dns"
    a.tray_command = ("tray-fest", "ordner-fest")
    a.run_in_session = lambda sid, cmd, cwd: started.append((cmd, cwd)) or 1
    fake.sessions = [(2, api.WTSActive, "lisa", 1, 555)]
    return a, rec, started, clock


@pytest.mark.parametrize("web_mode", ["blacklist", "whitelist"])
@pytest.mark.parametrize("payload", PAYLOADS)
def test_windows_policy_executes_nothing(windows, watched, tmp_path, payload, web_mode):
    a, rec, started, clock = windows

    async def main():
        await a.tick_once()
        await a.on_message(evil_policy(payload, "lisa", web_mode))
        for _ in range(3):
            clock[0] += 61
            await a.tick_once()
        a.dns.restore_adapters()
    asyncio.run(main())
    assert MARK in store.path(store.POLICY_FILE).read_text()
    rec.assert_clean()
    programs = {argv[0] for argv, _ in rec.calls}
    assert {"icacls", "powershell.exe", str(tmp_path / "unbound" / "unbound.exe")} <= programs
    assert started and set(started) == {("tray-fest", "ordner-fest")}   # Befehl der Tray-App steht fest
    conf = {f.name: f.read_text() for f in (tmp_path / "dns").iterdir()}
    assert "ok.example" in conf["zones.conf"] and not any(tainted(text) for text in conf.values())


def test_windows_update_needs_our_key(tmp_path, monkeypatch):
    """Der Server liefert Manifest und Installer. Ohne den Signaturschlüssel startet der Agent nichts: fremder
    Schlüssel, ausgetauschter Installer, fremder Pfad und eine alte, echt signierte Version scheitern."""
    ours, theirs = bytes(range(32)), bytes(range(1, 33))
    monkeypatch.setattr(upd, "UPDATE_DIR", tmp_path / "updates")
    monkeypatch.setattr(upd, "public_key", lambda: ed25519.public_key(ours))

    def attempt(secret, version="99.0.0", file=None, data=b"boese", signed=b"boese"):
        body = json.dumps({"version": version, "file": file or f"KidCTL-Setup-{version}.exe",
                           "sha256": hashlib.sha256(signed).hexdigest()}).encode()

        class Resp:
            def __init__(self, content):
                self.content = content

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, n):
                return self.content[:n]

        def opener(url, timeout):
            return Resp(base64.b64encode(ed25519.sign(secret, body)) if url.endswith(".sig")
                        else body if url.endswith(".json") else data)
        launched = []
        u = upd.Updater({"server_url": "https://x.example"}, opener=opener)
        u.launch = launched.append
        return u.run(force=True)[0], launched

    assert attempt(theirs) == ("failed", [])
    assert attempt(ours, data=b"ausgetauscht") == ("failed", [])
    assert attempt(ours, file="..\\..\\boese.exe") == ("failed", [])
    assert attempt(ours, version="0.1.0") == ("current", [])
    state, launched = attempt(ours)   # Gegenprobe: mit echter Signatur läuft es
    assert state == "running" and len(launched) == 1
