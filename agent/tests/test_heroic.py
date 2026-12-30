"""Heroic: Paket-Ordner, Electron, Spiele-Launcher-Regel, Spieleordner außerhalb des Homes."""

import asyncio
import getpass
import os
import subprocess

from kidctl_agent import kidmounts
from kidctl_agent.kidmounts import KidMounts
from kidctl_agent.programs import Allowed, classify, package_dirs
from test_kidmounts_steam import _real_link
from test_programs import proc

ME = getpass.getuser()

HEROIC = "/usr/bin/heroic"
PKG = "/usr/lib/heroic-games-launcher"
ELECTRON = "/usr/lib/electron43/electron"
QL = f"""heroic-games-launcher /usr/
heroic-games-launcher /usr/bin/
heroic-games-launcher {HEROIC}
heroic-games-launcher /usr/lib/
heroic-games-launcher {PKG}/
heroic-games-launcher {PKG}/app.asar
heroic-games-launcher {PKG}/app.asar.unpacked/
heroic-games-launcher {PKG}/app.asar.unpacked/build/
heroic-games-launcher {PKG}/app.asar.unpacked/build/bin/x64/linux/gogdl
heroic-games-launcher /usr/share/icons/
heroic-games-launcher /usr/share/icons/hicolor/
electron43 /usr/lib/
electron43 /usr/lib/electron43/
electron43 /usr/lib/electron43/electron
hicolor-icon-theme /usr/share/icons/
hicolor-icon-theme /usr/share/icons/hicolor/
"""


def test_package_dirs_only_exclusive_top_dirs():
    assert package_dirs(QL, {HEROIC}) == {HEROIC: (PKG,)}
    assert package_dirs(QL, {"/usr/bin/fehlt"}) == {}


def heroic_allowed(*keys):
    return Allowed(["/usr/lib/kidctl/*"], set(keys), frozenset({"/usr/bin/kwin_wayland"}), [],
                   steam_root="/srv/steam/kind/", pkg_dirs={HEROIC: (PKG,)})


ON = heroic_allowed(f"exe:{HEROIC}")
OFF = heroic_allowed()
MAIN = proc(ELECTRON, [ELECTRON, f"{PKG}/app.asar"], pid=50)
LAUNCH = proc("/usr/bin/sh", ["sh", HEROIC], pid=49)
PLASMA = proc("/usr/bin/plasmashell", pid=5)


def test_electron_main_allowed_via_package_dir():
    assert classify(MAIN, ON, ancestors=lambda: [PLASMA], environ=lambda: {}) is None
    assert classify(LAUNCH, ON) is None                                  # Starter-Skript aus /usr/bin
    v = classify(MAIN, OFF, ancestors=lambda: [PLASMA], environ=lambda: {})
    assert (v.key, v.name) == (f"exe:{PKG}/app.asar", "app.asar")
    # Hilfsprogramme aus dem Paket-Ordner (GOG-Downloader)
    assert classify(proc(f"{PKG}/app.asar.unpacked/build/bin/x64/linux/gogdl"), ON) is None
    # gogdl/legendary sind Python-Zipapps (#!/usr/bin/env python3)
    zipapp = proc("/usr/bin/python3.14", ["python3", f"{PKG}/app.asar.unpacked/build/bin/x64/linux/gogdl", "auth"])
    assert classify(zipapp, ON) is None and classify(zipapp, OFF) is not None


def test_electron_other_apps_and_injection_blocked():
    other = proc(ELECTRON, [ELECTRON, "/usr/lib/anderes/app.asar"], pid=60)
    assert classify(other, ON, ancestors=lambda: [PLASMA], environ=lambda: {}).key == "exe:/usr/lib/anderes/app.asar"
    bare = proc(ELECTRON, [ELECTRON], pid=61)
    assert classify(bare, ON, ancestors=lambda: [PLASMA]).key == f"exe:{ELECTRON}"
    for argv in ([ELECTRON, "-r", "/home/kind/x.js", f"{PKG}/app.asar"],
                 [ELECTRON, "--inspect=9229", f"{PKG}/app.asar"],
                 [ELECTRON, "--remote-debugging-port=9222", f"{PKG}/app.asar"]):
        v = classify(proc(ELECTRON, argv, pid=62), ON, ancestors=lambda: [PLASMA], environ=lambda: {})
        assert v is not None, argv
    for env in ({"ELECTRON_RUN_AS_NODE": "1"}, {"NODE_OPTIONS": "--require /home/kind/x.js"}):
        v = classify(MAIN, ON, ancestors=lambda: [PLASMA], environ=lambda e=env: e)
        assert v is not None and "fremdem Code" in v.detail


def test_electron_helpers_need_allowed_main():
    renderer = proc(ELECTRON, [ELECTRON, "--type=renderer", "--foo"], pid=70)
    crashpad = proc("/usr/lib/electron43/chrome_crashpad_handler", pid=71)
    other_main = proc(ELECTRON, [ELECTRON, "/usr/lib/anderes/app.asar"], pid=72)
    for helper in (renderer, crashpad):
        assert classify(helper, ON, ancestors=lambda: [MAIN, PLASMA]) is None
        assert classify(helper, ON, ancestors=lambda: [other_main, PLASMA]) is not None
        assert classify(helper, ON, ancestors=lambda: [PLASMA]) is not None


def test_launcher_descendants_allowed_only_when_launcher_allowed():
    wine = proc("/srv/heroic/kind/tools/wine/GE-Proton/bin/wine64", pid=80)
    game = proc("/srv/heroic/kind/Games/Spiel/start.sh", pid=81)
    gogdl = proc(f"{PKG}/app.asar.unpacked/build/bin/x64/linux/gogdl", pid=79)
    assert classify(wine, ON, ancestors=lambda: [gogdl, MAIN, PLASMA]) is None
    assert classify(game, ON, ancestors=lambda: [MAIN, PLASMA]) is None
    assert classify(wine, OFF, ancestors=lambda: [gogdl, MAIN, PLASMA]) is not None
    assert classify(wine, ON, ancestors=lambda: [PLASMA]) is not None              # direkt gestartet
    # Proton aus der Steam-Bibliothek: nur mit Steam-Freigabe, dann auch über Heroic
    proton = proc("/srv/steam/kind/steamapps/common/Proton 9.0/files/bin/wine64", pid=82)
    both = heroic_allowed(f"exe:{HEROIC}", "exe:/usr/bin/steam")
    assert classify(proton, both, ancestors=lambda: [MAIN, PLASMA]) is None
    assert classify(proton, ON, ancestors=lambda: [MAIN, PLASMA]).name == "Steam"


def test_orphaned_launcher_child_keeps_lineage(tmp_path):
    """wineserver wird nach dem Start verwaist; nach einer Policy-Änderung (erneute Prüfung) darf er
    nicht beendet werden – solange Heroic freigegeben bleibt."""
    from kidctl_agent.watcher import ProgramWatcher

    wineserver = proc("/srv/heroic/kind/tools/wine/bin/wineserver", pid=90, uid=1001)
    procs = {50: MAIN, 90: wineserver}
    wineserver_child = wineserver.__class__(**{**wineserver.__dict__, "ppid": 50})
    killed = []

    async def notify(*a, **kw):
        pass

    class FakeAgent:

        lang_of = staticmethod(lambda user: "de")
        policy = None
        pause_users = frozenset()
        desktop = type("D", (), {"notify": staticmethod(notify)})()

    w = ProgramWatcher(FakeAgent(), kill=lambda pid, sig: killed.append(pid), read=lambda pid: procs.get(pid))
    w.base_exact = frozenset({"/usr/bin/kwin_wayland"})
    allowed = ON
    w._targets = {1001: ("kind", "enforce", allowed)}
    procs[90] = wineserver_child                     # Start: Elternprozess ist Heroic
    asyncio.run(w.check_pid(90))
    assert killed == [] and (90, 1) in w.lineage
    procs[90] = wineserver                           # verwaist (ppid 1)
    w.handled.clear()                                # Policy geändert
    asyncio.run(w.check_pid(90))
    assert killed == []
    # Heroic-Freigabe entzogen -> beenden
    w._targets, w._effective = {1001: ("kind", "enforce", OFF)}, None
    w.handled.clear()
    asyncio.run(w.check_pid(90))
    assert killed == [90]


# ---------- Spieleordner ----------

def _heroic_home(tmp_path, monkeypatch, existing=True):
    home = tmp_path / "home" / ME
    home.mkdir(parents=True)
    if existing:
        (home / "Games/Heroic/Spiel").mkdir(parents=True)
        (home / ".config/heroic/tools/wine").mkdir(parents=True)
        (home / ".cache/legendary/vendored/Cryptodome").mkdir(parents=True)
    root = tmp_path / "srv-heroic"
    monkeypatch.setattr(kidmounts, "HEROIC_INSTALLED", tmp_path)
    monkeypatch.setattr(kidmounts, "HEROIC_ROOT", root)
    monkeypatch.setattr(kidmounts, "STEAM_ROOT_OWNER", os.getuid())
    monkeypatch.setattr(kidmounts, "safe_home", lambda u: str(home) if u == ME else None)
    return home, root / ME


def test_heroic_links_created(tmp_path, monkeypatch):
    home, lib = _heroic_home(tmp_path, monkeypatch, existing=False)
    m = KidMounts(run=_real_link, in_use=lambda h: True)
    m.ensure_libraries({ME})
    assert os.readlink(home / "Games/Heroic") == str(lib / "Games")
    assert os.readlink(home / ".config/heroic/tools") == str(lib / "tools")
    assert os.readlink(home / ".local/share/umu") == str(lib / "umu")
    assert os.readlink(home / ".cache/legendary") == str(lib / "cache/legendary")
    assert os.readlink(home / ".cache/heroic_gogdl") == str(lib / "cache/heroic_gogdl")
    assert (lib / "Games").is_dir() and (lib / "tools").is_dir()
    assert oct(lib.stat().st_mode & 0o777) == "0o700" and m.lib_problems == {}


def test_heroic_dirs_moved_after_logout(tmp_path, monkeypatch):
    home, lib = _heroic_home(tmp_path, monkeypatch)
    logged_in = {"yes": True}
    m = KidMounts(run=_real_link, in_use=lambda h: logged_in["yes"])
    m.ensure_libraries({ME})
    assert (home / "Games/Heroic").is_dir() and not (home / "Games/Heroic").is_symlink()
    # Cache sofort ersetzt (neu erzeugbar), echte Ordner warten auf die Abmeldung
    assert os.readlink(home / ".cache/legendary") == str(lib / "cache/legendary")
    assert m.lib_pending == {(ME, "Games/Heroic"), (ME, ".config/heroic/tools")}
    assert "nach der Abmeldung" in m.lib_problems[("heroic", ME)]
    logged_in["yes"] = False
    assert m.releasable()
    m.ensure_libraries({ME})
    assert os.readlink(home / "Games/Heroic") == str(lib / "Games")
    assert (lib / "Games/Spiel").is_dir() and (lib / "tools/wine").is_dir()
    assert m.lib_problems == {} and m.lib_pending == set()


def test_heroic_move_refuses_symlinked_components(tmp_path, monkeypatch):
    home, lib = _heroic_home(tmp_path, monkeypatch)
    victim = tmp_path / "fremd"
    (victim / "heroic/tools").mkdir(parents=True)
    import shutil
    shutil.rmtree(home / ".config")
    (home / ".config").symlink_to(victim)
    m = KidMounts(run=lambda *c: subprocess.CompletedProcess(c, 3, "", ""), in_use=lambda h: False)
    m.ensure_libraries({ME})
    assert (victim / "heroic/tools").is_dir()
    assert "nicht verschiebbar" in m.lib_problems[("heroic", ME)]


def test_heroic_time_attributed_to_launcher():
    from kidctl_agent.apptime import AppIndex
    ix = AppIndex({f"exe:{HEROIC}"}, {HEROIC: (PKG,)})
    assert ix.key_for(MAIN) == f"exe:{HEROIC}"
    assert ix.key_for(proc(f"{PKG}/app.asar.unpacked/build/bin/x64/linux/gogdl")) == f"exe:{HEROIC}"
    assert ix.key_for(proc(ELECTRON, [ELECTRON, "/usr/lib/anderes/app.asar"])) is None


def test_electron_rewritten_cmdline():
    """Chromium überschreibt /proc/<pid>/cmdline mit einem einzigen String (auf dem
    Entwicklungsrechner mit electron43 nachgemessen) – Hauptprozess und Hilfsprozesse."""
    main = proc(ELECTRON, [f"{ELECTRON} {PKG}/app.asar"], pid=50)
    zygote = proc(ELECTRON, [f"{ELECTRON} --type=zygote --no-zygote-sandbox"], pid=51)
    assert classify(main, ON, ancestors=lambda: [PLASMA], environ=lambda: {}) is None
    assert classify(zygote, ON, ancestors=lambda: [main, PLASMA]) is None
    assert classify(zygote, ON, ancestors=lambda: [PLASMA]) is not None
    bad = proc(ELECTRON, [f"{ELECTRON} --inspect=9229 {PKG}/app.asar"], pid=52)
    assert classify(bad, ON, ancestors=lambda: [PLASMA], environ=lambda: {}) is not None
    from kidctl_agent.apptime import AppIndex
    assert AppIndex({f"exe:{HEROIC}"}, {HEROIC: (PKG,)}).key_for(main) == f"exe:{HEROIC}"


def test_heroic_move_refuses_symlinked_target_parent(tmp_path, monkeypatch):
    """Das Kind ersetzt /srv/heroic/<kind>/cache durch einen Verweis -> nichts wird dorthin bewegt."""
    home, lib = _heroic_home(tmp_path, monkeypatch)
    victim = tmp_path / "system"
    victim.mkdir()
    lib.mkdir(parents=True)
    (lib / "cache").symlink_to(victim)
    m = KidMounts(run=lambda *c: subprocess.CompletedProcess(c, 3, "", ""), in_use=lambda h: False)
    m.ensure_libraries({ME})
    assert list(victim.iterdir()) == []
    assert (home / ".cache/legendary/vendored").is_dir()
    assert "nicht verschiebbar" in m.lib_problems[("heroic", ME)]


# ---------- noexec für Spieleordner ohne Launcher-Freigabe ----------

def test_sync_libraries_mounts_and_unmounts(tmp_path, monkeypatch):
    from test_kidmounts_steam import FakeSystemd
    root = tmp_path / "srv-steam"
    (root / "kind").mkdir(parents=True)
    monkeypatch.setattr(kidmounts, "STEAM_ROOT", root)
    monkeypatch.setattr(kidmounts, "STEAM_ROOT_OWNER", os.getuid())
    path = str(root / "kind")
    sysd = FakeSystemd()
    mounted = set()
    m = KidMounts(run=sysd, mounts=lambda: mounted)
    m.sync_libraries({path})
    assert ("systemd-mount", "--options=bind,noexec,nosuid,nodev",
            f"--description={kidmounts.LIB_DESCRIPTION}", path, path) in sysd.calls
    # Steam freigegeben -> sofort aushängen (nur eigene Mounts mit passender Beschreibung)
    mounted.add(path)
    sysd.calls.clear()
    monkeypatch.setattr(m, "ours", lambda parents, desc: {path} if desc == kidmounts.LIB_DESCRIPTION else set())
    m.sync_libraries(set())
    assert [c for c in sysd.calls if c[0] == "systemd-umount"] == [("systemd-umount", path)]
    # Symlink statt Ordner -> nichts einhängen
    (root / "boese").symlink_to(tmp_path)
    sysd.calls.clear()
    m.sync_libraries({str(root / "boese")})
    assert not [c for c in sysd.calls if c[0] == "systemd-mount"]


def test_locked_libraries_follow_permissions(tmp_path, monkeypatch):
    from kidctl_agent import agent as agent_mod
    monkeypatch.setattr(kidmounts, "STEAM_INSTALLED", tmp_path)
    monkeypatch.setattr(kidmounts, "HEROIC_INSTALLED", tmp_path)
    monkeypatch.setattr(agent_mod, "safe_home", lambda u: "/home/" + u)
    a = agent_mod.Agent.__new__(agent_mod.Agent)
    perms = {"keys": set()}

    class W:
        def targets(self):
            return {1001: ("kind", perms.get("mode", "enforce"), heroic_allowed(*perms["keys"]))}
    a.programs = W()
    steam, heroic = str(kidmounts.STEAM_ROOT / "kind"), str(kidmounts.HEROIC_ROOT / "kind")
    assert a.locked_libraries() == {steam, heroic}
    perms["mode"] = "audit"     # „Nur protokollieren“ sperrt nichts
    assert a.locked_libraries() == set()
    del perms["mode"]
    perms["keys"] = {f"exe:{HEROIC}"}
    assert a.locked_libraries() == {steam}
    perms["keys"] = {f"exe:{HEROIC}", "exe:/usr/bin/steam"}
    assert a.locked_libraries() == set()


def test_short_lived_child_after_parent_exited():
    """Kurzlebige Container-Prozesse (pv-try-setlocale): Ist der Elternprozess bei der Prüfung schon
    beendet, gilt dessen gemerkte Kette – auch wenn er selbst ohne Kette erlaubt war (Shell-Skript)."""
    from kidctl_agent.watcher import ProgramWatcher

    async def notify(*a, **kw):
        pass

    class FakeAgent:

        lang_of = staticmethod(lambda user: "de")
        policy = None
        pause_users = frozenset()
        desktop = type("D", (), {"notify": staticmethod(notify)})()

    locale_gen = proc("/usr/bin/bash", ["sh", "/usr/lib/pressure-vessel/from-host/libexec/steam-runtime-tools-0/pv-locale-gen"],
                      pid=91, uid=1001)
    locale_gen = locale_gen.__class__(**{**locale_gen.__dict__, "ppid": 50})
    setlocale = proc("/usr/lib/pressure-vessel/from-host/libexec/steam-runtime-tools-0/pv-try-setlocale", pid=92, uid=1001)
    setlocale = setlocale.__class__(**{**setlocale.__dict__, "ppid": 91})
    procs = {50: MAIN, 91: locale_gen, 92: setlocale}
    killed = []
    w = ProgramWatcher(FakeAgent(), kill=lambda pid, sig: killed.append(pid), read=lambda pid: procs.get(pid))
    w.base_exact = frozenset({"/usr/bin/kwin_wayland"})
    w._targets = {1001: ("kind", "enforce", ON)}
    asyncio.run(w.check_pid(91))
    assert killed == [] and (91, 1) in w.lineage
    del procs[91]                                    # pv-locale-gen schon beendet
    asyncio.run(w.check_pid(92))
    assert killed == []
    # ohne Heroic-Freigabe gesperrt (die Kette allein erlaubt nichts)
    w2 = ProgramWatcher(FakeAgent(), kill=lambda pid, sig: killed.append(pid), read=lambda pid: procs.get(pid))
    w2.base_exact = w.base_exact
    w2._targets = {1001: ("kind", "enforce", OFF)}
    w2.lineage = dict(w.lineage)
    asyncio.run(w2.check_pid(92))
    assert killed == [92]


def test_custom_program_package_dirs_recomputed():
    """Eigenes Programm der Eltern (git): Paket-Ordner werden nachberechnet, ohne es aus der
    Basisliste zu nehmen."""
    from kidctl_agent.watcher import ProgramWatcher

    class FakeAgent:

        lang_of = staticmethod(lambda user: "de")
        policy = None
        pause_users = frozenset()
    w = ProgramWatcher(FakeAgent())
    calls = []
    import kidctl_agent.watcher as wmod
    orig_base, orig_dirs = wmod._compute_base, wmod._compute_pkg_dirs
    wmod._compute_base = lambda pk, app_exes, ex, gr=(), db=None: calls.append(("base", set(app_exes))) or frozenset({"/usr/bin/x"})
    wmod._compute_pkg_dirs = lambda exes, db=None: calls.append(("dirs", set(exes))) or {"/usr/bin/git": ("/usr/lib/git-core",)}
    try:
        assert w.pkg_dirs_outdated({"/usr/bin/git"})
        asyncio.run(w.refresh_base({"/usr/bin/kate"}, {"/usr/bin/git"}))
    finally:
        wmod._compute_base, wmod._compute_pkg_dirs = orig_base, orig_dirs
    assert calls == [("base", {"/usr/bin/kate"}), ("dirs", {"/usr/bin/kate", "/usr/bin/git"})]
    assert not w.pkg_dirs_outdated({"/usr/bin/git", "/usr/bin/kate"})
    a = Allowed(["/usr/lib/kidctl/*"], {"exe:/usr/bin/git"}, frozenset(), [], pkg_dirs=w.pkg_dirs)
    assert classify(proc("/usr/lib/git-core/git-remote-https"), a) is None
