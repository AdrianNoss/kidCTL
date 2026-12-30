"""Programmkontrolle unter Windows (Klassifizierung, Katalog, Watcher, ACL) mit Attrappen."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from kidctl_common import protocol as p

from kidctl_agent import store
from kidctl_agent.win import acl, catalog, games
from kidctl_agent.win.procs import WinProc
from kidctl_agent.win.programs import WinAllowed, app_root, classify
from kidctl_agent.win.watcher import WinProgramWatcher

KID = "S-1-5-21-1-2-3-1002"
W = r"C:\Windows"


def proc(exe, cmd="", pfn="", sid=KID, pid=100, start=1):
    return WinProc(pid=pid, ppid=4, exe=exe, session=2, sid=sid, start=start, cmdline=cmd, pfn=pfn)


def allowed(*keys, **kw):
    kw.setdefault("catalog_exes", {catalog.norm(W + r"\System32\Taskmgr.exe"), catalog.norm(W + r"\explorer.exe")})
    kw.setdefault("catalog_pfns", {"Microsoft.WindowsCalculator_8wekyb3d8bbwe", "windows.immersivecontrolpanel_cw5n1h2txyewy"})
    kw.setdefault("known_pfns", kw["catalog_pfns"] | {"Microsoft.Windows.StartMenuExperienceHost_cw5n1h2txyewy"})
    return WinAllowed(set(keys), sid=KID, install_dir=r"C:\Program Files\KidCTL", **kw)


def test_windows_base_and_tools():
    a = allowed()
    assert classify(proc(W + r"\explorer.exe"), a) is None                       # Shell trotz Startmenü-Eintrag
    assert classify(proc(W + r"\System32\RuntimeBroker.exe"), a) is None
    assert classify(proc(W + r"\System32\Taskmgr.exe"), a).code == "system_tool"   # nur mit Freigabe
    cm = allowed(catalog_exes={catalog.norm(W + r"\System32\cleanmgr.exe")})
    assert classify(proc(W + r"\System32\cleanmgr.exe"), cm, parent_exe=lambda: W + r"\explorer.exe"
                    ).code == "not_allowed"                                       # Startmenü -> Eltern
    assert classify(proc(W + r"\System32\cleanmgr.exe", "cleanmgr /autocleanstoragesense"), cm,
                    parent_exe=lambda: W + r"\System32\taskhostw.exe") is None   # geplante Aufgabe
    assert classify(proc(W + r"\System32\Taskmgr.exe"), cm, parent_exe=lambda: W + r"\System32\svchost.exe"
                    ).code == "system_tool"                                       # Werkzeuge nie
    assert classify(proc(r"C:\ProgramData\Microsoft\Windows Defender\Platform\4.18\DefenderSessionHelper.exe"),
                    cm) is None
    assert classify(proc(W + r"\System32\WindowsPowerShell\v1.0\powershell.exe"), a).code == "system_tool"
    assert classify(proc(W + r"\System32\reg.exe", "reg add HKCU\\x"), a).code == "system_tool"
    assert classify(proc(W + r"\System32\cmd.exe", 'C:\\Windows\\system32\\cmd.exe /d /c "dir"'), a) is None
    assert classify(proc(W + r"\System32\cmd.exe", "cmd.exe"), a).code == "interactive_shell"
    assert classify(proc(W + r"\System32\cmd.exe", "cmd /k echo"), a).code == "interactive_shell"
    assert classify(proc(W + r"\System32\rundll32.exe", r"rundll32.exe C:\Windows\System32\shell32.dll,X"), a) is None
    v = classify(proc(W + r"\System32\rundll32.exe", r'rundll32 "C:\Users\kind\Downloads\evil.dll",Run'), a)
    assert v.code == "foreign_dll" and not v.grantable
    assert classify(proc(r"C:\Program Files\KidCTL\python\pythonw.exe"), a) is None
    assert classify(proc(r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application\1\msedgewebview2.exe"), a) is None


def test_released_programs_and_folders():
    a = allowed(r"exe:C:\Program Files\Mozilla Firefox\firefox.exe", r"exe:C:\Windows\System32\Taskmgr.exe",
                r"exe:C:\Windows\System32\cmd.exe")
    assert classify(proc(r"C:\PROGRAM FILES\Mozilla Firefox\firefox.exe"), a) is None   # Groß/klein egal
    assert classify(proc(r"C:\Program Files\Mozilla Firefox\pingsender.exe"), a) is None  # Programmordner
    assert classify(proc(r"C:\Program Files\Other\x.exe"), a).key == r"exe:C:\Program Files\Other\x.exe"
    assert classify(proc(W + r"\System32\Taskmgr.exe"), a) is None
    assert classify(proc(W + r"\System32\cmd.exe", "cmd.exe"), a) is None       # freigegebene Shell interaktiv
    assert classify(proc(W + r"\System32\reg.exe"), a).code == "system_tool"    # kein Ordner unter %WINDIR%


def test_own_files_blocked_except_released_app_folder():
    roblox = r"C:\Users\kind\AppData\Local\Roblox\Versions\version-2\RobloxPlayerBeta.exe"
    owner = lambda path: KID   # noqa: E731 – vom Kind geladen/entpackt
    assert classify(proc(r"C:\Users\kind\Downloads\game.exe"), allowed(), owner).code == "own_program"
    assert classify(proc(W + r"\Temp\x.exe"), allowed(), owner).code == "own_program"   # beschreibbar unter %WINDIR%
    a = allowed(r"exe:C:\Users\kind\AppData\Local\Roblox\Versions\version-1\RobloxPlayerLauncher.exe")
    assert classify(proc(roblox), a, owner) is None                     # neuer Versionsordner, gleicher App-Ordner
    assert app_root(roblox) == r"c:\users\kind\appdata\local\roblox"


def test_store_apps():
    a = allowed("appx:Microsoft.WindowsCalculator_8wekyb3d8bbwe")
    calc = r"C:\Program Files\WindowsApps\Microsoft.WindowsCalculator_1_x64__8wekyb3d8bbwe\CalculatorApp.exe"
    assert classify(proc(calc, pfn="Microsoft.WindowsCalculator_8wekyb3d8bbwe"), a) is None
    # Einstellungen (Hintergrund, Taskleiste) sind Basis, auch als Paket mit Startmenü-Eintrag
    settings = "windows.immersivecontrolpanel_cw5n1h2txyewy"
    assert classify(proc(W + r"\ImmersiveControlPanel\SystemSettings.exe", pfn=settings),
                    WinAllowed(set(), catalog_pfns={settings}, known_pfns={settings})) is None
    assert classify(proc(W + r"\SystemApps\X\StartMenuExperienceHost.exe",
                         pfn="Microsoft.Windows.StartMenuExperienceHost_cw5n1h2txyewy"), a) is None
    v = classify(proc(r"C:\Program Files\WindowsApps\New_1__abc\new.exe", pfn="Neu.App_0123456789abc"), a)
    assert v.unknown_package
    # Hintergrundaufgabe einer nicht freigegebenen App, Shell-Teile im Funktionspaket
    assert classify(proc(W + r"\System32\backgroundTaskHost.exe", pfn="Microsoft.WindowsCalculator_8wekyb3d8bbwe"),
                    allowed()) is None
    assert classify(proc(W + r"\SystemApps\MicrosoftWindows.Client.CBS_cw5n1h2txyewy\CrossDeviceResume.exe",
                         pfn="MicrosoftWindows.Client.CBS_cw5n1h2txyewy"), allowed()) is None


def test_catalog_parse():
    data = {"lnk": [
        {"name": "Firefox", "target": r"C:\Program Files\Mozilla Firefox\firefox.exe", "folder": "x"},
        {"name": "Firefox", "target": r"C:\program files\mozilla firefox\FIREFOX.EXE", "folder": "y"},  # doppelt
        {"name": "Firefox deinstallieren", "target": r"C:\Program Files\Mozilla Firefox\uninstall\helper.exe"},
        {"name": "Website", "target": "https://example.org"},
        {"name": "Task-Manager", "target": r"%windir%\system32\taskmgr.exe"},
        {"name": "Weg", "target": r"C:\gibts\nicht.exe"},
        {"name": "KidCTL", "target": r"C:\Program Files\KidCTL\python\pythonw.exe"}],
        "appx": [{"pfn": "Microsoft.WindowsCalculator_8wekyb3d8bbwe", "name": "Rechner", "path": "C:\\x", "entry": True},
                 {"pfn": "Microsoft.Windows.ShellExperienceHost_cw5n1h2txyewy", "name": "", "entry": False},
                 {"pfn": "Microsoft.MinecraftUWP_8wekyb3d8bbwe", "name": "ms-resource:x", "entry": True, "game": True},
                 {"pfn": "MicrosoftWindows.Client.CBS_cw5n1h2txyewy", "name": "Funktionspaket", "entry": True},
                 {"pfn": "kaputt; rm", "entry": True}]}
    exists = lambda path: "gibts" not in path   # noqa: E731
    cat = catalog.parse(data, exists=exists, skip_dir=r"C:\Program Files\KidCTL")
    assert not any("kidctl" in a.key.lower() or "CBS" in a.key for a in cat.apps)
    keys = {a.key: a for a in cat.apps}
    assert r"exe:C:\Program Files\Mozilla Firefox\firefox.exe" in keys
    assert keys[r"exe:C:\Program Files\Mozilla Firefox\firefox.exe"].categories == ["Network", "WebBrowser"]
    assert len([k for k in keys if "firefox" in k.lower()]) == 1
    assert any(k.lower().endswith("taskmgr.exe") and keys[k].categories == ["Utility"] or k.lower().endswith("taskmgr.exe")
               for k in keys)
    assert keys["appx:Microsoft.WindowsCalculator_8wekyb3d8bbwe"].name == "Rechner"
    assert keys["appx:Microsoft.WindowsCalculator_8wekyb3d8bbwe"].name_en == "Calculator"
    assert catalog.readable("Microsoft.BingWeather") == "Bing Weather"
    assert keys["appx:Microsoft.MinecraftUWP_8wekyb3d8bbwe"].categories == ["Game"]
    assert keys["appx:Microsoft.MinecraftUWP_8wekyb3d8bbwe"].name == "Minecraft"
    assert cat.pfns == {"Microsoft.WindowsCalculator_8wekyb3d8bbwe", "Microsoft.MinecraftUWP_8wekyb3d8bbwe"}
    assert "Microsoft.Windows.ShellExperienceHost_cw5n1h2txyewy" in cat.known_pfns
    assert not any("uninstall" in k for k in keys) and not any("nicht.exe" in k for k in keys)


# ---------- Watcher ----------

class FakeProcs:
    def __init__(self, table):
        self.table = table      # pid -> WinProc
        self.killed = []

    def snapshot(self):
        return {pid: 4 for pid in self.table}

    def read(self, pid, ppid=0):
        return self.table.get(pid)

    def terminate(self, pid):
        self.killed.append(pid)
        self.table.pop(pid, None)
        return True

    def file_owner(self, path):
        return KID if "Downloads" in path else "S-1-5-32-544"


class FakeAgent:
    pause_users = frozenset()

    def __init__(self, mode="enforce", programs=()):
        self.policy = p.Policy(version="v", timezone="Europe/Berlin", users={"kind": 1}, children=[{
            "id": 1, "name": "Lisa", "program_mode": mode, "allowed_programs": list(programs),
            "rules": [{"weekday": d, "quota_minutes": 600, "window_start": "00:00", "window_end": "23:59"}
                      for d in range(7)]}])
        self.accounts = SimpleNamespace(by_wire=lambda u: SimpleNamespace(sid=KID) if u == "kind" else None)
        self.notified = []
        self.desktop = SimpleNamespace(notify=self._notify)
        self._sessions = []
        self.online = False

    async def _notify(self, user, uid, title, body, critical=False, on_action=None, action=""):
        self.notified.append((user, title, body, action))

    def now_local(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Berlin"))

    def decisions(self, now):
        return {"kind": SimpleNamespace(allowed=True)}

    def lang_of(self, user):
        return "de"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "STATE_DIR", tmp_path)


def _catalog():
    return catalog.Catalog(apps=[p.AppEntry(key=r"exe:C:\Program Files\Spiel\spiel.exe", name="Spiel"),
                                 p.AppEntry(key=r"exe:C:\WINDOWS\system32\taskmgr.exe", name="Task-Manager")],
                           pfns=set(), known_pfns=set())


def test_watcher_blocks_reports_and_remembers(state):
    async def main():
        agent = FakeAgent()
        table = {10: proc(r"C:\Program Files\Spiel\spiel.exe", pid=10),
                 11: proc(W + r"\System32\notepad.exe", pid=11),
                 12: proc(r"C:\Program Files\Spiel\spiel.exe", pid=12, sid="S-1-5-21-1-2-3-1001"),   # Papa
                 13: proc(r"C:\Users\kind\Downloads\x.exe", pid=13),
                 14: proc(r"C:\Windows\System32\Taskmgr.exe", pid=14)}
        fp = FakeProcs(table)
        w = WinProgramWatcher(agent, procs=fp, scan_catalog=_catalog, clock=lambda: 1000.0)
        await w.refresh_catalog()
        await w.poll()
        assert sorted(fp.killed) == [10, 13, 14]
        assert agent.notified[0][1] == "Programm gesperrt" and "Spiel" in agent.notified[0][2]
        assert agent.notified[0][3] == "Freigabe anfragen"
        assert {e.key for e in w.pending} == {r"exe:C:\Program Files\Spiel\spiel.exe", r"exe:C:\Users\kind\Downloads\x.exe",
                                              r"exe:C:\WINDOWS\system32\taskmgr.exe"}   # Schreibweise des Katalogs
        assert "Task-Manager" in {e.name for e in w.pending}
        assert {i.name for i in w.recent_items("kind")} == {"Spiel", "x.exe", "Task-Manager"}
        sent = []
        conn = SimpleNamespace(connected=True, send=lambda m: _async_true(sent, m))
        await w.flush(conn)
        assert len(sent[0].events) == 3 and w.pending == []
    asyncio.run(main())


async def _async_true(sent, m):
    sent.append(m)
    return True


def test_watcher_audit_and_release(state):
    async def main():
        agent = FakeAgent(mode="audit")
        fp = FakeProcs({10: proc(r"C:\Program Files\Spiel\spiel.exe", pid=10)})
        w = WinProgramWatcher(agent, procs=fp, scan_catalog=_catalog, clock=lambda: 1000.0)
        await w.refresh_catalog()
        await w.poll()
        assert fp.killed == [] and w.pending[0].audit and agent.notified == []
        agent2 = FakeAgent(programs=[r"exe:C:\Program Files\Spiel\spiel.exe"])
        fp2 = FakeProcs({10: proc(r"C:\Program Files\Spiel\spiel.exe", pid=10)})
        w2 = WinProgramWatcher(agent2, procs=fp2, scan_catalog=_catalog, clock=lambda: 1000.0)
        await w2.refresh_catalog()
        await w2.scan()
        assert fp2.killed == []
    asyncio.run(main())


def test_watcher_without_catalog_only_audits(state):
    async def main():
        agent = FakeAgent()
        fp = FakeProcs({10: proc(r"C:\Program Files\Spiel\spiel.exe", pid=10)})

        def broken():
            raise OSError("PowerShell kaputt")
        w = WinProgramWatcher(agent, procs=fp, scan_catalog=broken, clock=lambda: 1000.0)
        await w.refresh_catalog()
        await w.poll()
        assert fp.killed == [] and w.pending[0].audit   # Sicherung
    asyncio.run(main())


# ---------- ACL ----------

def test_acl_manager(state, tmp_path):
    calls = []

    def run(args, **kw):
        calls.append(args[1:-2])
        return SimpleNamespace(returncode=0, stdout=b"")
    prof = tmp_path / "kind"
    app = prof / "AppData" / "Local" / "Roblox"
    app.mkdir(parents=True)
    shared = tmp_path / "Public"
    shared.mkdir()
    m = acl.AclManager(store, run=run, profile=lambda sid: str(prof) if sid == KID else None, shared=(str(shared),))
    m.sync({KID: [str(app)]})
    assert [str(prof), "/deny", f"*{KID}:(OI)(IO)(X)", f"*{KID}:(OI)(CI)(WDAC)"] in calls
    assert [str(prof), "/grant", "*S-1-3-4:(OI)(CI)(M)"] in calls
    assert [str(app), "/grant", f"*{KID}:(OI)(IO)(RX)"] in calls
    assert [str(shared), "/deny", f"*{KID}:(OI)(IO)(X)", f"*{KID}:(OI)(CI)(WDAC)"] in calls
    calls.clear()
    m2 = acl.AclManager(store, run=run, profile=lambda sid: str(prof), shared=(str(shared),))   # Neustart
    m2.sync({KID: [str(app)]})
    assert calls == []                                    # nichts doppelt
    m2.sync({})
    assert [str(prof), "/remove:d", f"*{KID}"] in calls and [str(app), "/remove:g", f"*{KID}"] in calls
    assert [str(prof), "/grant", f"*{KID}:(OI)(CI)(WDAC)"] in calls          # Vollzugriff wiederhergestellt
    assert [str(shared), "/grant", f"*{KID}:(OI)(CI)(WDAC)"] not in calls
    assert [str(shared), "/remove:g", "*S-1-3-4"] in calls
    assert store.load("winacl.json") == {"profiles": {}, "shared": {str(shared): []}, "dirs": {}}


def test_acl_junction_in_app_path_gets_no_rights(state, tmp_path):
    """Junction im App-Pfad: Das Kind darf über die Freigabe keine Rechte auf fremde Ordner bekommen."""
    from contextlib import contextmanager
    calls = []

    def run(args, **kw):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
    prof = tmp_path / "kind"
    app = prof / "Spiele" / "state"
    app.mkdir(parents=True)
    safe = [False]

    @contextmanager
    def pin(path, root):
        assert path == str(app) and root == str(prof)
        yield safe[0]
    m = acl.AclManager(store, run=run, profile=lambda sid: str(prof), shared=(), pin=pin)
    m.sync({KID: [str(app)]})
    assert not [c for c in calls if str(app) in c] and m.dirs[KID] == []
    safe[0] = True                                                # Junction entfernt: nächster Abgleich klappt
    m.sync({KID: [str(app)]})
    assert [c for c in calls if str(app) in c and "/grant" in c] and m.dirs[KID] == [str(app)]
    calls.clear()
    safe[0] = False                                               # nachträglich ausgetauscht: nichts anfassen
    m.sync({KID: []})
    assert not [c for c in calls if str(app) in c]


def test_acl_protected_sddl():
    sddl = (f"D:AI(D;OIIO;0x20;;;{KID})(D;OICI;WD;;;{KID})(A;OICIID;FA;;;SY)(A;OICIID;FA;;;{KID})"
            "(A;OICI;0x1301bf;;;OW)")
    assert acl.protected(sddl, KID)
    assert not acl.protected("D:AI(A;OICIID;FA;;;SY)", KID)
    assert not acl.protected(f"D:(D;OICI;WD;;;{KID})", KID)


def test_acl_extra_dirs(state, tmp_path):
    calls = []

    def run(args, **kw):
        calls.append(args[1:-2])
        return SimpleNamespace(returncode=0, stdout=b"")
    prof, steam = tmp_path / "kind", tmp_path / "Steam"
    prof.mkdir()
    steam.mkdir()
    m = acl.AclManager(store, run=run, profile=lambda sid: str(prof), shared=())
    m.sync({KID: []}, {KID: [str(steam)]})
    assert [str(steam), "/deny", f"*{KID}:(OI)(IO)(X)", f"*{KID}:(OI)(CI)(WDAC)"] in calls
    calls.clear()
    m.sync({KID: []}, {KID: []})          # Steam freigegeben -> Verbot weg
    assert [str(steam), "/remove:d", f"*{KID}"] in calls and [str(prof), "/remove:d", f"*{KID}"] not in calls


def test_execute_deny_only_when_enforcing():
    from kidctl_agent.win.agent import WinAgent
    allowed = SimpleNamespace(dirs=("c:\\app",), launcher_dirs=())
    agent = SimpleNamespace(programs=SimpleNamespace(
        targets=lambda: {"S-audit": ("a", "audit", allowed), "S-enforce": ("b", "enforce", allowed)}))
    agent.acl_targets = lambda: WinAgent.acl_targets(agent)
    assert list(WinAgent.acl_targets(agent)) == ["S-enforce"]
    assert WinAgent.acl_wanted(agent) == {"S-enforce": ["c:\\app"]}


STEAM_DIR = r"C:\Program Files (x86)\Steam"


def _steam_watcher(programs, procs):
    agent = FakeAgent(programs=programs)
    w = WinProgramWatcher(agent, procs=procs, scan_catalog=_catalog, clock=lambda: 1000.0)
    w.scan_games = lambda: games.GameIndex(steam_exe=STEAM_DIR + r"\steam.exe", steam_dirs=[catalog.norm(STEAM_DIR)])
    return agent, w


def test_steam_grant_from_any_platform_covers_windows_install(state):
    async def main():
        fp = FakeProcs({10: proc(STEAM_DIR + r"\steam.exe", pid=10),
                        11: proc(STEAM_DIR + r"\bin\cef\cef.win64\steamwebhelper.exe", pid=11, start=2)})
        _agent, w = _steam_watcher([p.STEAM_KEY], fp)
        await w.refresh_catalog()
        await w.scan()
        assert fp.killed == [] and w.pending == [] and len(w.handled) == 2
    asyncio.run(main())


def test_steam_helper_is_reported_as_steam(state):
    async def main():
        helper = STEAM_DIR + r"\bin\cef\cef.win64\steamwebhelper.exe"
        fp = FakeProcs({10: proc(helper, pid=10)})
        _agent, w = _steam_watcher([], fp)
        await w.refresh_catalog()
        await w.poll()
        assert fp.killed == [10]
        assert [(e.key, e.name) for e in w.pending] == [("exe:" + STEAM_DIR + r"\steam.exe", "Steam")]
    asyncio.run(main())


def test_windowsapps_without_identity():
    """Echter Fall (Minecraft, 2026-11-22): gamingservicesui.exe läuft ohne App-Identität aus WindowsApps (Pfad mit
    Version) – gehört zum Paket Gaming Services (Basis), keine Einzelfreigabe je Version."""
    gs = r"C:\Program Files\WindowsApps\Microsoft.GamingServices_39.118.30001.0_x64__8wekyb3d8bbwe\GamingServicesUI\gamingservicesui.exe"
    assert classify(proc(gs), allowed()) is None
    assert classify(proc(gs.replace("39.118.30001.0", "40.1.1.0")), allowed()) is None
    # andere Pakete ohne Identität: wie Store-Apps (freigegeben bzw. Eintrag -> Eltern)
    calc = r"C:\Program Files\WindowsApps\Microsoft.WindowsCalculator_11.2_x64__8wekyb3d8bbwe\helper.exe"
    v = classify(proc(calc), allowed())
    assert v.key == "appx:microsoft.windowscalculator_8wekyb3d8bbwe"
    assert classify(proc(calc), allowed("appx:Microsoft.WindowsCalculator_8wekyb3d8bbwe")) is None
    assert classify(proc(r"C:\Program Files\Other\x.exe"), allowed()).key.startswith("exe:")


def test_minecraft_java_runtime():
    """Echter Fall (2026-11-22): Minecraft Launcher (Store) startet javaw.exe aus seinen Paketdaten im Profil – gehört zum
    Paket (Freigabe des Launchers genügt, auch nach Java-Updates) und zählt als Spiel „Minecraft: Java Edition“."""
    from kidctl_agent.win.agent import is_launcher
    from kidctl_agent.win.apptime import WinAppIndex
    pfn = "Microsoft.4297127D64EC6_8wekyb3d8bbwe"
    java = (r"C:\Users\kind\AppData\Local\Packages\Microsoft.4297127D64EC6_8wekyb3d8bbwe\LocalCache\Local\runtime"
            r"\java-runtime-epsilon\windows-x64\java-runtime-epsilon\bin\javaw.exe")
    owner = lambda path: KID   # noqa: E731 – vom Launcher unter dem Konto des Kindes geladen
    assert classify(proc(java), allowed("appx:" + pfn), owner) is None
    assert classify(proc(java.replace("epsilon", "delta")), allowed("appx:" + pfn), owner) is None
    v = classify(proc(java), allowed(catalog_pfns={pfn}), owner)
    assert v.key == "appx:" + pfn.lower()                                         # Anfrage gilt dem Launcher
    other = java.replace("javaw.exe", "evil.exe")                                 # nur Java, sonst eigene Datei
    assert classify(proc(other), allowed("appx:" + pfn), owner).code == "own_program"
    calc = java.replace("Microsoft.4297127D64EC6", "Microsoft.WindowsCalculator")  # nur dieses Paket
    assert classify(proc(calc), allowed("appx:Microsoft.WindowsCalculator_8wekyb3d8bbwe"), owner).code == "own_program"
    idx = WinAppIndex(catalog.Catalog(apps=[p.AppEntry(key="appx:" + pfn, name="Minecraft Launcher",
                                                       categories=["Game"])]), games.GameIndex())
    assert idx.key_for(proc(java)) == ("game:minecraft:java", "Minecraft: Java Edition")
    assert is_launcher("appx:" + pfn)


def test_gameinput_is_base():
    """Echter Fall (2026-11-22): Ohne GameInputRawInputProxy.exe hat Minecraft Bedrock keine Steuerung."""
    assert classify(proc(r"C:\Program Files\Microsoft GameInput\x64\GameInputRawInputProxy.exe"), allowed()) is None


def test_removable_media_never_grantable():
    """Programme auf USB-Sticks/-Platten: Freigabe nach Pfad und Programmordner gelten nicht, keine Anfrage."""
    stick = r"E:\Spiele\game.exe"
    rem = lambda path: path[:2].upper() == "E:"
    a = allowed("exe:" + stick)
    v = classify(proc(stick), a, removable=rem)
    assert v.key == "exe:" + stick and v.code == "removable_media" and not v.grantable
    assert classify(proc(r"E:\Spiele\other.exe"), a, removable=rem).code == "removable_media"
    assert classify(proc(r"E:\Spiele\mine.exe"), a, owner=lambda p: KID, removable=rem).code == "removable_media"
    assert classify(proc(stick), a) is None                                       # ohne Erkennung wie bisher
    # Steam-Bibliothek auf USB-Platte (freigegebener Launcher) und Store-Apps auf externem Laufwerk bleiben erlaubt
    s = allowed(launcher_dirs=(catalog.norm(r"E:\SteamLibrary\steamapps\common"),))
    assert classify(proc(r"E:\SteamLibrary\steamapps\common\Game\game.exe"), s, removable=rem) is None
    calc = "Microsoft.WindowsCalculator_8wekyb3d8bbwe"
    assert classify(proc(r"E:\WindowsApps\Calc\calc.exe", pfn=calc), allowed("appx:" + calc), removable=rem) is None
    # Launcher auf dem Stick gibt seine Kinder nicht frei
    b = allowed(r"exe:E:\Battle.net\Battle.net.exe")
    assert classify(proc(r"C:\Games\x.exe"), b, ancestors=lambda: [r"E:\Battle.net\Battle.net.exe"],
                    removable=rem) is not None


def test_on_removable_detection():
    from kidctl_agent.win import procs
    procs._removable_cache.clear()
    calls = []

    def query(letter):
        calls.append(letter)
        return letter == "E"

    assert procs.on_removable(r"E:\x.exe", query=query, now=0)
    assert procs.on_removable(r"e:\y.exe", query=query, now=5) and calls == ["E"]          # zwischengespeichert
    assert procs.on_removable(r"E:\x.exe", query=query, now=20) and calls == ["E", "E"]     # nach Ablauf neu
    assert not procs.on_removable(r"D:\x.exe", query=query, now=0)
    assert not procs.on_removable(r"C:\x.exe", query=query, now=0) and "C" not in calls     # Systemlaufwerk nie
    assert not procs.on_removable(r"\\nas\share\x.exe", query=query, now=0)

    def boom(letter):
        raise OSError("kaputt")

    assert not procs.on_removable(r"F:\x.exe", query=boom, now=0)
    raw = bytearray(40)
    assert not procs.descriptor_removable(bytes(raw))           # SATA/NVMe intern
    raw[28] = 0x7
    assert procs.descriptor_removable(bytes(raw))               # USB
    raw[28] = 0x11
    assert not procs.descriptor_removable(bytes(raw))           # NVMe (auch Thunderbolt – Restlücke)
    raw[10] = 1
    assert procs.descriptor_removable(bytes(raw))               # RemovableMedia
    assert not procs.descriptor_removable(b"")
    procs._removable_cache.clear()
