"""USB-Datenträger (Linux): Erkennung über sysfs/udev, Sperrliste, Einhängepunkte, Handys, Hinweise und Anfrage."""

import asyncio
import subprocess
from pathlib import Path

from kidctl_common import protocol as p

from kidctl_agent import usbmedia
from kidctl_agent.usbmedia import Found, UsbLinux
from test_tray import ME, make_agent

ROOT = Path(__file__).resolve().parents[2]


def _fake_sys(tmp: Path):
    sys, udev = tmp / "sys", tmp / "udev"
    udev.mkdir(parents=True)

    def block(name, majmin, props, size="62521344"):
        d = sys / "block" / name
        d.mkdir(parents=True)
        (d / "dev").write_text(majmin + "\n")
        (d / "size").write_text(size + "\n")
        (udev / f"b{majmin}").write_text("".join(f"E:{k}={v}\n" for k, v in props.items()))
    block("sda", "8:0", {"ID_BUS": "ata", "ID_SERIAL_SHORT": "INTERN123"})
    block("sdb", "8:16", {"ID_BUS": "usb", "ID_SERIAL_SHORT": "4c530001231108117151", "ID_VENDOR": "SanDisk",
                          "ID_MODEL": "Ultra_Fit"})
    block("sdc", "8:32", {"ID_BUS": "usb", "ID_SERIAL_SHORT": "0123456789ABCDEF", "ID_VENDOR": "Generic"})
    block("sr0", "11:0", {"ID_BUS": "ata", "ID_CDROM_MEDIA": "1"})
    block("sr1", "11:1", {"ID_BUS": "ata"})                                        # ohne Scheibe
    block("sdd", "8:48", {"ID_BUS": "usb", "ID_SERIAL_SHORT": "LEER123456"}, size="0")   # leerer Kartenleser
    block("loop0", "7:0", {})
    usb = sys / "bus" / "usb" / "devices" / "1-2"
    usb.mkdir(parents=True)
    for f, v in {"busnum": "1", "devnum": "7", "dev": "189:6", "serial": "R58M12345XY"}.items():
        (usb / f).write_text(v + "\n")
    (sys / "bus" / "usb" / "devices" / "1-2:1.0").mkdir()
    (udev / "c189:6").write_text("E:ID_MTP_DEVICE=1\nE:ID_VENDOR_FROM_DATABASE=Samsung Electronics\nE:ID_MODEL=Galaxy\n")
    return sys, udev


def test_detection(tmp_path):
    sys, udev = _fake_sys(tmp_path)
    found = usbmedia.block_devices(sys, udev) + usbmedia.phone_devices(sys, udev)
    assert [(f.node, f.media.kind, f.media.serial) for f in found] == [
        ("/dev/sdb", "disk", "4C530001231108117151"), ("/dev/sdc", "disk", None), ("/dev/sr0", "optical", None),
        ("/dev/bus/usb/001/007", "phone", "R58M12345XY")]
    assert found[0].media.model == "Ultra Fit" and found[0].media.size_bytes == 62521344 * 512
    assert found[3].media.vendor == "Samsung Electronics"


def test_policy_file_takes_only_valid_serials():
    text = usbmedia.policy_text({"max"}, {"4C530001231108117151", "ABCD\nblock papa", "ABCD\n", "ab cd", ""})
    assert text.splitlines()[1:] == ["block max", "allow 4C530001231108117151"]


def test_policy_file_and_media_check(tmp_path):
    assert usbmedia.write_policy({"max"}, {"4C530001231108117151"}, tmp_path)
    assert not usbmedia.write_policy({"max"}, {"4C530001231108117151"}, tmp_path)   # unverändert
    text = (tmp_path / "usb-policy").read_text()
    assert "block max\n" in text and "allow 4C530001231108117151\n" in text
    script = ROOT / "packaging" / "usb" / "kidctl-media-check"
    body = script.read_text().replace("POLICY=/run/kidctl/usb-policy", f"POLICY={tmp_path}/usb-policy")
    check = tmp_path / "check.sh"
    check.write_text(body)

    def run(*args):
        return subprocess.run(["sh", str(check), *args], capture_output=True, text=True).stdout.strip()
    mount = "org.freedesktop.udisks2.filesystem-mount"
    assert run("max", mount, "4c530001231108117151") == "ok"      # erlaubt (Kleinschreibung egal)
    assert run("max", mount, "ANDERER1234") == "deny"
    assert run("max", mount, "") == "deny"
    assert run("max", "org.freedesktop.udisks2.loop-setup", "") == "deny"
    assert run("papa", mount, "ANDERER1234") == "ok"                 # nicht gesperrt
    (tmp_path / "usb-policy").unlink()
    assert run("max", mount, "ANDERER1234") == "ok"                  # ohne Sperrliste: niemand ausgesperrt
    rule = (ROOT / "packaging" / "usb" / "49-kidctl-media.rules").read_text()
    assert "/usr/lib/kidctl/kidctl-media-check" in rule and "loop-setup" in rule


MOUNTINFO = """\
40 30 8:17 / /run/media/max/STICK rw,nosuid,nodev,relatime shared:1 - vfat /dev/sdb1 rw
41 30 8:33 / /run/media/max/FREMD rw,nosuid,nodev,relatime shared:2 - vfat /dev/sdc1 rw
42 30 8:49 / /run/media/papa/PAPA rw,nosuid,nodev,relatime shared:3 - vfat /dev/sdd1 rw
43 30 8:1 / /home rw,relatime shared:4 - ext4 /dev/sda1 rw
"""


def test_apply_mounts_and_phone(tmp_path):
    calls = []

    def run(*cmd):
        calls.append(cmd)
        out = "user:max:rw-\n" if cmd[0] == "getfacl" else ""
        return subprocess.CompletedProcess(cmd, 1 if cmd[-2:] == ("umount", "/run/media/max/FREMD") else 0, out, "")
    u = UsbLinux(run=run, mountinfo=lambda: MOUNTINFO, run_dir=tmp_path, disk_of=lambda s: s.rstrip("0123456789"))
    found = [Found("/dev/sdb", p.MediaDevice(serial="4C530001231108117151")),
             Found("/dev/sdc", p.MediaDevice(serial="FREMD12345")),
             Found("/dev/bus/usb/001/007", p.MediaDevice(serial="R58M12345XY", kind="phone"))]
    u.apply({"max"}, {"4C530001231108117151"}, {"max": 1001}, found)
    ns = [c[5:] for c in calls if c[0] == "nsenter"]
    assert ("mount", "-o", "remount,noexec,nosuid,nodev", "/run/media/max/STICK") in ns     # erlaubt: noexec
    assert ("umount", "/run/media/max/FREMD") in ns                                           # fremd: aushängen
    assert ("mount", "-o", "remount,ro,noexec,nosuid,nodev", "/run/media/max/FREMD") in ns  # belegt: nur lesen
    assert not any("/run/media/papa/PAPA" in c for c in ns)                                   # nicht gesperrt
    assert ("setfacl", "-x", "u:max", "/dev/bus/usb/001/007") in calls
    calls.clear()                                                                               # weiter belegt:
    u.mountinfo = lambda: MOUNTINFO.replace("rw,nosuid,nodev,relatime shared:2", "ro,nosuid,nodev,noexec shared:2")
    u.apply({"max"}, {"4C530001231108117151"}, {"max": 1001}, found)
    ns = [c[5:] for c in calls if c[0] == "nsenter"]
    assert ("umount", "/run/media/max/FREMD") in ns                                           # still weiter versuchen
    assert not any(c[0] == "mount" and c[-1] == "/run/media/max/FREMD" for c in ns)            # schon nur lesen
    assert u._stuck == {"/run/media/max/FREMD"}
    calls.clear()
    u.apply(set(), set(), {"max": 1001}, found)                                                 # niemand gesperrt
    assert calls == [] and "block" not in (tmp_path / "usb-policy").read_text()


def test_parse_mountinfo_escapes():
    line = r"40 30 8:17 / /run/media/max/MEIN\040STICK rw,nosuid shared:1 - vfat /dev/sdb1 rw"
    assert usbmedia.parse_mountinfo(line) == [("/run/media/max/MEIN STICK", "/dev/sdb1", {"rw", "nosuid"})]
    assert usbmedia.owner_of("/run/media/max/X") == "max" and usbmedia.owner_of("/mnt/x") is None


def test_core_notifies_and_requests(tmp_path):
    async def scenario():
        a, desk = make_agent(connected=True)
        a.policy.children[0].usb_block = True
        a.policy.usb_allowed = ["4C530001231108117151"]
        stick = p.MediaDevice(serial="4C530001231108117151", vendor="SanDisk", model="Ultra")
        other = p.MediaDevice(serial="FREMD12345", vendor="Intenso")
        cheap = p.MediaDevice(serial=None, vendor="Generic")
        await a.usb_seen([], {ME: 1001})                       # Start: nichts melden
        await a.usb_seen([stick, other, cheap], {ME: 1001})
        notes = [(s[1], s[2]) for s in desk.sent]
        assert notes == [("Datenträger gesperrt", "„Intenso“ ist gesperrt. Du kannst deine Eltern um Freigabe bitten."),
                         ("Datenträger gesperrt", "„Generic“ ist gesperrt und kann nicht einzeln freigegeben werden.")]
        reports = [m for m in a.conn.sent if isinstance(m, p.MediaReport)]
        assert [d.serial for d in reports[-1].devices] == ["4C530001231108117151", "FREMD12345"]
        assert [(i.access_kind, i.key) for i in a.tray_blocked(ME).items] == [("usb", "usb:FREMD12345")]
        ok, err = await a.tray_access(ME, "usb:FREMD12345", "für die Schule")
        assert err == ""
        req = [m for m in a.conn.sent if isinstance(m, p.AccessRequest)][-1]
        assert (req.access_kind, req.key, req.name) == ("usb", "usb:FREMD12345", "Intenso")
        await a.usb_seen([stick, other, cheap], {ME: 1001})     # unverändert: kein neuer Hinweis
        assert len(desk.sent) == 2
        a.policy.children[0].usb_block = False                 # Sperre aus und wieder an, Geräte stecken weiter:
        await a.usb_seen([stick, other, cheap], {ME: 1001})
        a.policy.children[0].usb_block = True
        await a.usb_seen([stick, other, cheap], {ME: 1001})
        assert len(desk.sent) == 4                              # wieder gemeldet
        await a.usb_seen([stick, cheap], {ME: 1001})           # abgezogen …
        await a.usb_seen([stick, other, cheap], {ME: 1001})    # … und wieder eingesteckt: erneut gemeldet
        assert len(desk.sent) == 5 and "Intenso" in desk.sent[-1][2]
        a.policy.usb_allowed = None                            # alter Server: nichts melden, nichts anfragen
        n = len(a.conn.sent)
        await a.usb_seen([stick], {ME: 1001})
        await a.usb_seen([stick, other], {ME: 1001})
        assert len(a.conn.sent) == n and "nicht einzeln" in desk.sent[-1][2]
    asyncio.run(scenario())
