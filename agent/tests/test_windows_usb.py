"""USB-Datenträger unter Windows (ohne Windows testbar): Deskriptor, Soll-Werte, Registry-Abgleich."""

from kidctl_common import protocol as p

from kidctl_agent.win import usbmedia as wu
from kidctl_agent.win.procs import DRIVE_CDROM, DRIVE_REMOVABLE

ALLOWED = "4C530001231108117151"


def descriptor(vendor=b"SanDisk", product=b"Ultra", serial=b"4C530001231108117151", bus=0x7):
    head = bytearray(40)
    strings = b""
    offsets = []
    for s in (vendor, product, serial):
        offsets.append(40 + len(strings))
        strings += s + b"\0"
    head[12:16] = offsets[0].to_bytes(4, "little")
    head[16:20] = offsets[1].to_bytes(4, "little")
    head[24:28] = offsets[2].to_bytes(4, "little")
    head[28:32] = bus.to_bytes(4, "little")
    return bytes(head) + strings


def test_descriptor_and_media():
    assert wu.parse_descriptor(descriptor()) == ("SanDisk", "Ultra", "4C530001231108117151", 7)
    m = wu.media_for(DRIVE_REMOVABLE, descriptor(), 32 * 10**9)
    assert (m.kind, m.serial, m.vendor, m.size_bytes) == ("disk", ALLOWED, "SanDisk", 32 * 10**9)
    assert wu.media_for(DRIVE_REMOVABLE, descriptor(bus=0xC)).kind == "card"
    iso = wu.media_for(DRIVE_CDROM, descriptor(serial=b"ISOSERIAL1", bus=0xF))
    assert (iso.kind, iso.serial) == ("optical", None)                    # Abbild: nie erlaubbar
    assert wu.parse_descriptor(b"\0" * 8) == ("", "", "", 0)


def test_wanted():
    stick = p.MediaDevice(serial=ALLOWED)
    other = p.MediaDevice(serial="FREMD12345")
    assert wu.wanted(True, [], {ALLOWED})[("", "Deny_All")] == 1
    lifted = wu.wanted(True, [stick], {ALLOWED})
    assert lifted[("", "Deny_All")] is None and lifted[(f"\\{wu.WPD_CLASSES[0]}", "Deny_Read")] == 1
    assert wu.wanted(True, [stick, other], {ALLOWED})[("", "Deny_All")] == 1   # fremdes Gerät sperrt alles
    assert wu.wanted(True, [p.MediaDevice(serial=None)], {ALLOWED})[("", "Deny_All")] == 1
    assert set(wu.wanted(False, [other], set()).values()) == {None}


class FakeReg:
    def __init__(self, loaded=("S-1",)):
        self.values, self._loaded = {}, set(loaded)

    def loaded(self, sid):
        return sid in self._loaded

    def get(self, sid, sub, name):
        return self.values.get((sid, sub, name))

    def set(self, sid, sub, name, value):
        self.values[(sid, sub, name)] = value

    def delete(self, sid, sub, name):
        self.values.pop((sid, sub, name), None)


def test_apply_and_cleanup():
    reg = FakeReg(loaded=("S-1", "S-2"))
    u = wu.UsbWindows(registry=reg, scan=lambda: [], present=lambda: [])
    reg.set("S-2", "", "Deny_All", 1)                       # von den Eltern selbst gesetzt (ohne Markierung)
    u.apply({"S-1": True, "S-2": False, "S-3": True}, {ALLOWED}, [])
    assert reg.get("S-1", "", "Deny_All") == 1 and reg.get("S-1", "", "kidctl") == 1
    assert reg.get("S-2", "", "Deny_All") == 1                # fremde Werte bleiben
    assert not any(k[0] == "S-3" for k in reg.values)         # Profil nicht geladen
    u.apply({"S-1": True}, {ALLOWED}, [p.MediaDevice(serial=ALLOWED)])
    assert reg.get("S-1", "", "Deny_All") is None and reg.get("S-1", f"\\{wu.WPD_CLASSES[1]}", "Deny_Write") == 1
    assert u.check({"S-1": True}) == []
    reg.delete("S-1", f"\\{wu.WPD_CLASSES[1]}", "Deny_Write")
    assert u.check({"S-1": True}) and (u.forget() or True)
    u.apply({"S-1": False}, set(), [])                       # ausgeschaltet: aufräumen
    assert not any(k[0] == "S-1" for k in reg.values)


PNPUTIL = """Microsoft-PnP-Hilfsprogramm

Instanz-ID:                 USBSTOR\\Disk&Ven_SanDisk&Prod_Ultra&Rev_1.00\\4C530001231108117151&0
Gerätebeschreibung:         SanDisk Ultra USB Device
Klassenname:                DiskDrive
Status:                     Gestartet

Instanz-ID:                 USBSTOR\\Disk&Ven_Intenso&Prod_Stick&Rev_1.00\\FREMD12345&0
Klassenname:                DiskDrive

Instanz-ID:                 SCSI\\Disk&Ven_Samsung&Prod_SSD_980\\5&1a2b3c&0&000000
Klassenname:                DiskDrive
"""


def test_parse_pnputil():
    devs = wu.parse_pnputil(PNPUTIL, "DiskDrive")
    assert [(d.serial, d.phone) for d in devs] == [(ALLOWED, False), ("FREMD12345", False)]   # interne Platte nie
    phone = wu.parse_pnputil("Instance ID:   USB\\VID_04E8&PID_6860\\R58M12345XY\n"
                             "Instance ID:   SWD\\WPDBUSENUM\\_??_USBSTOR#Disk\n", "WPD")
    assert [(d.serial, d.phone) for d in phone] == [("R58M12345XY", True)]


def test_restart_on_change():
    """Windows wendet die Richtlinie nur beim Ankommen eines Geräts an – Änderungen brauchen einen Neustart."""
    reg = FakeReg()
    restarted = []
    present = wu.parse_pnputil(PNPUTIL, "DiskDrive") + [wu.PnpDevice("USB\\VID_1\\PHONE12345", "PHONE12345", True)]
    u = wu.UsbWindows(registry=reg, scan=lambda: [], present=lambda: present, restart=restarted.append)
    stick, other = p.MediaDevice(serial=ALLOWED), p.MediaDevice(serial="FREMD12345")
    u.apply({"S-1": True}, {ALLOWED}, [stick, other])          # Sperre an: alle steckenden Geräte
    assert [i.rsplit("\\", 1)[-1] for i in restarted] == [f"{ALLOWED}&0", "FREMD12345&0", "PHONE12345"]
    restarted.clear()
    u.apply({"S-1": True}, {ALLOWED}, [stick, other])          # unverändert: nichts
    assert restarted == []
    u.apply({"S-1": True}, {ALLOWED}, [stick])                 # nur Erlaubtes: erlaubter Stick wird frei
    assert [i.rsplit("\\", 1)[-1] for i in restarted] == [f"{ALLOWED}&0", "FREMD12345&0"]
    restarted.clear()
    u.apply({"S-1": False}, set(), [stick])                    # Sperre aus: nur das Handy ändert sich noch
    assert [i.rsplit("\\", 1)[-1] for i in restarted] == ["PHONE12345"]
