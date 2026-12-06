"""Paketdatenbank: dpkg (Debian/Ubuntu) und rpm (Fedora/openSUSE) neben pacman."""

import os

from kidctl_agent import pkgdb
from kidctl_agent.programs import closure, package_dirs

DPKG = "\n".join([
    "ii \tubuntu-desktop-minimal\t\tgdm3, gnome-shell\tnautilus | thunar, snapd:any (>= 2.6)\t",
    "ii \tgdm3\t\tlibc6 (>= 2.34), gnome-session-bin\t\t",
    "ii \tgnome-shell\tlibc6\tmutter-common, gnome-shell-common (= 46.0-0ubuntu6)\t\tnotification-daemon",
    "ii \tgnome-session-bin\t\t\t\t",
    "ii \tnautilus\t\t\t\t",
    "ii \tsnapd\t\t\t\t",
    "rc \tentfernt\t\t\t\t",
    "ii \tlibc6:amd64\t\t\t\t",
    "ii \tgrep\t\t\t\t\tyes",
    "it \tlibglib2.0-0t64:amd64\t\t\t\t",          # Trigger ausstehend (apt läuft gerade)
    "iU \thalb\t\t\t\t",
])


def test_parse_dpkg_query_and_closure():
    deps, provides, groups = pkgdb.parse_dpkg_query(DPKG)
    assert "entfernt" not in deps and "halb" not in deps and groups == {"grep": {"essential"}}
    assert "libglib2.0-0t64" in deps
    assert deps["ubuntu-desktop-minimal"] == ["gdm3", "gnome-shell", "nautilus", "thunar", "snapd"]
    assert provides["notification-daemon"] == "gnome-shell"
    # Empfehlungen zählen, nicht installierte Alternativen (thunar) werden übersprungen
    assert closure(deps, provides, ["ubuntu-desktop-minimal"]) == {
        "ubuntu-desktop-minimal", "gdm3", "gnome-shell", "gnome-session-bin", "nautilus", "snapd", "libc6"}


def test_dpkg_files_and_listing(tmp_path):
    info, root = tmp_path / "info", tmp_path / "root"
    info.mkdir()
    (root / "usr" / "bin").mkdir(parents=True)
    os.symlink("usr/bin", root / "bin")                # usrmerge
    (root / "sbin").mkdir()                             # nicht zusammengeführt
    (info / "nautilus.list").write_text("/.\n/usr\n/usr/bin\n/usr/bin/nautilus\n/usr/lib/nautilus\n"
                                        "/usr/lib/nautilus/ext.so\n")
    (info / "coreutils:amd64.list").write_text("/bin\n/bin/ls\n/sbin/x\n")
    (info / "nautilus.md5sums").write_text("egal")
    db = pkgdb.Dpkg(str(info), str(root))
    assert db.merged == {"/bin": "/usr/bin"}
    assert sorted(db.files(["coreutils", "fehlt"])) == ["/sbin/x", "/usr/bin", "/usr/bin/ls"]
    listing = db.listing().splitlines()
    assert "nautilus /usr/lib/nautilus/" in listing and "nautilus /usr/bin/nautilus" in listing
    assert package_dirs(db.listing(), {"/usr/bin/nautilus"}) == {"/usr/bin/nautilus": ("/usr/lib/nautilus",)}


def test_detect(monkeypatch, tmp_path):
    monkeypatch.setattr(pkgdb.Pacman, "db_path", str(tmp_path / "pacman"))
    monkeypatch.setattr(pkgdb.Dpkg, "db_path", str(tmp_path / "status"))
    monkeypatch.setattr(pkgdb, "RPM_DBS", (str(tmp_path / "rpmdb.sqlite"),))
    assert pkgdb.detect() is None
    (tmp_path / "rpmdb.sqlite").write_text("")
    assert isinstance(pkgdb.detect(), pkgdb.Rpm)
    (tmp_path / "status").write_text("")
    assert isinstance(pkgdb.detect(), pkgdb.Dpkg)
    (tmp_path / "pacman").mkdir()
    assert isinstance(pkgdb.detect(), pkgdb.Pacman)


# Ausgabe von rpm -qa --qf RPM_FORMAT (Felder durch Tab, Listen durch „|“)
RPM = "\n".join([
    "plasma-workspace\tsddm|libc.so.6()(64bit)|/usr/bin/sh|rpmlib(PayloadIsZstd) <= 5.4.18-1|\t"
    "(kwin-wayland if wayland-session)|ksplash >= 6|\tplasma-workspace = 6.8|plasma-session|",
    "sddm\tconfig(sddm) = 0.21|systemd|\t\tsddm = 0.21|display-manager|",
    "glibc\t\t\tlibc.so.6()(64bit)|glibc = 2.44|",
    "bash\t\t\tbash = 5.3|",
    "kwin-wayland\t\t\tkwin-wayland = 6.8|",
    "systemd\t\t\tsystemd = 258|",
    "",
])


def test_parse_rpm_query_and_closure():
    deps, provides, groups = pkgdb.parse_rpm_query(RPM)
    assert groups == {}
    # rpmlib()/config() entfallen, Versionen weg, Bedingungen mit allen Namen
    assert deps["plasma-workspace"] == ["sddm", "libc.so.6()(64bit)", "/usr/bin/sh", "kwin-wayland",
                                        "wayland-session", "ksplash"]
    assert deps["sddm"] == ["systemd"]
    assert provides["libc.so.6()(64bit)"] == "glibc" and provides["display-manager"] == "sddm"
    provides["/usr/bin/sh"] = "bash"   # löst Rpm.packages() über „rpm -qf“ auf
    assert closure(deps, provides, ["plasma-workspace"]) == {
        "plasma-workspace", "sddm", "systemd", "glibc", "bash", "kwin-wayland"}


def test_rpm_packages_files_listing(monkeypatch, tmp_path):
    calls = []

    def fake_run(*cmd, timeout=60):
        calls.append(cmd)
        if cmd[:2] == ("rpm", "-qa") and cmd[3] == pkgdb.RPM_FORMAT:
            return RPM
        if cmd[:2] == ("rpm", "-q"):
            return "/usr/bin/sddm\n/usr/lib/sddm\n(contains no files)\n"
        return ("sddm\t-rwxr-xr-x\t/usr/bin/sddm\nsddm\tdrwxr-xr-x\t/usr/lib/sddm\n"
                "sddm\t-rw-r--r--\t/usr/lib/sddm/x.conf\nleer\t\t(contains no files)\n")

    class Done:
        def __init__(self, out):
            self.stdout, self.returncode = out, 0

    monkeypatch.setattr(pkgdb, "_run", fake_run)
    monkeypatch.setattr(pkgdb.subprocess, "run", lambda cmd, **kw: Done("bash\n"))
    (tmp_path / "Packages.db").write_text("")
    db = pkgdb.Rpm((str(tmp_path / "rpmdb.sqlite"), str(tmp_path / "Packages.db")))
    assert db.db_path == str(tmp_path / "Packages.db")      # openSUSE (ndb)
    deps, provides, _ = db.packages()
    assert provides["/usr/bin/sh"] == "bash"
    assert db.files(["sddm"]) == ["/usr/bin/sddm", "/usr/lib/sddm"] and db.files([]) == []
    assert db.listing().splitlines() == ["sddm /usr/bin/sddm", "sddm /usr/lib/sddm/", "sddm /usr/lib/sddm/x.conf"]
    assert package_dirs(db.listing(), {"/usr/bin/sddm"}) == {"/usr/bin/sddm": ("/usr/lib/sddm",)}
