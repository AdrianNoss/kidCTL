"""USB-Datenträger unter Windows sperren (außer erlaubten Geräten der Familie).

Windows kennt keine Sperre „je Benutzer und je Gerät“, nur die Wechselmedien-Richtlinie je Benutzer
(``HKU\\<SID>\\Software\\Policies\\Microsoft\\Windows\\RemovableStorageDevices``). Ablauf je gesperrtem Kind mit
geladenem Profil:

- Standard: ``Deny_All`` = 1 (Sticks, Platten, Speicherkarten, CD/DVD, Abbilder, Handys).
- Stecken ausschließlich erlaubte Datenträger (und mindestens einer): ``Deny_All`` aus, Handys/WPD
  (``{6AC27878-…}``, ``{F33FDC04-…}``) bleiben gesperrt. Kommt ein fremder Datenträger dazu, sofort wieder
  ``Deny_All``.
- Nicht (mehr) gesperrt: eigene Werte entfernen – nur, wenn die Markierung ``kidctl`` zeigt, dass sie von uns sind.
- Windows wertet die Richtlinie nur aus, wenn ein Gerät ankommt (VM-geprüft, Windows 11 Home: ``gpupdate`` hilft
  nicht). Ändert sich die Sperre, startet der Agent darum die steckenden Geräte neu, deren Zugriff sich ändert
  (``pnputil /restart-device``) – nur USB-Speicher (``USBSTOR\\``, ``SD\\``) und Handys (``USB\\``, Klasse WPD), nie
  interne Platten. Jede Ankunft lässt Windows die Richtlinie für alle Laufwerke neu lesen: Kommt ein fremder
  Datenträger dazu, ist auch ein erlaubter gesperrt, bis der fremde wieder abgezogen ist (siehe docs/limitations).

Erkennung der Datenträger über die Laufwerksbuchstaben (``GetDriveTypeW`` + ``IOCTL_STORAGE_QUERY_PROPERTY``),
Seriennummer aus dem ``STORAGE_DEVICE_DESCRIPTOR``. Handys (WPD) haben keinen Laufwerksbuchstaben: Sie sind nicht
einzeln erlaubbar (siehe docs/limitations).
"""

from __future__ import annotations

import logging
import os
import string
import subprocess
from dataclasses import dataclass

from kidctl_common import protocol as p

log = logging.getLogger("kidctl.usb")

POLICY_KEY = r"Software\Policies\Microsoft\Windows\RemovableStorageDevices"
WPD_CLASSES = ("{6AC27878-A6FA-4155-BA85-F98F491D4F33}", "{F33FDC04-D1AC-4E8E-9A30-19BBD4B108AE}")
MARK = "kidctl"
BUS_SD, BUS_MMC, BUS_VIRTUAL, BUS_FILE = 0xC, 0xD, 0xE, 0xF


def _cstr(raw: bytes, offset: int) -> str:
    if offset <= 0 or offset >= len(raw):
        return ""
    end = raw.find(b"\0", offset)
    return raw[offset:end if end >= 0 else len(raw)].decode("ascii", "replace").strip()


def parse_descriptor(raw: bytes) -> tuple[str, str, str, int]:
    """``STORAGE_DEVICE_DESCRIPTOR`` -> (Hersteller, Produkt, Seriennummer, Bus)."""
    if len(raw) < 32:
        return "", "", "", 0

    def dword(at: int) -> int:
        return int.from_bytes(raw[at:at + 4], "little")
    return _cstr(raw, dword(12)), _cstr(raw, dword(16)), _cstr(raw, dword(24)), dword(28)


def media_for(drive_type: int, raw: bytes, size: int = 0) -> p.MediaDevice:
    from .procs import DRIVE_CDROM
    vendor, product, serial, bus = parse_descriptor(raw)
    kind = ("optical" if drive_type == DRIVE_CDROM or bus in (BUS_VIRTUAL, BUS_FILE)
            else "card" if bus in (BUS_SD, BUS_MMC) else "disk")
    return p.MediaDevice(serial=None if kind == "optical" and bus in (BUS_VIRTUAL, BUS_FILE)
                         else p.normalize_serial(serial),
                         kind=kind, vendor=vendor[:64], model=product[:128], size_bytes=max(0, size))


def scan_drives() -> list[p.MediaDevice]:   # pragma: no cover - nur unter Windows
    """Angeschlossene Wechseldatenträger (je Gerät einmal, auch bei mehreren Partitionen)."""
    import ctypes
    from ctypes import POINTER, byref, c_void_p, c_wchar_p, sizeof
    from ctypes import wintypes as w

    from . import api
    from .procs import DRIVE_CDROM, DRIVE_FIXED, DRIVE_REMOVABLE, IOCTL_STORAGE_QUERY_PROPERTY, descriptor_removable
    system = os.environ.get("SystemDrive", "C:")[:1].upper()
    drive_type = api._fn("kernel32", "GetDriveTypeW", w.UINT, c_wchar_p)
    create = api._fn("kernel32", "CreateFileW", w.HANDLE, c_wchar_p, w.DWORD, w.DWORD, c_void_p, w.DWORD, w.DWORD,
                     w.HANDLE)
    ioctl = api._fn("kernel32", "DeviceIoControl", w.BOOL, w.HANDLE, w.DWORD, c_void_p, w.DWORD, c_void_p,
                    w.DWORD, POINTER(w.DWORD), c_void_p)
    free = api._fn("kernel32", "GetDiskFreeSpaceExW", w.BOOL, c_wchar_p, c_void_p, c_void_p, c_void_p)
    mask = api._fn("kernel32", "GetLogicalDrives", w.DWORD)()
    out, seen = [], set()
    for i, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << i) or letter == system:
            continue
        kind = drive_type(f"{letter}:\\")
        if kind not in (DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_CDROM):
            continue
        h = create(f"\\\\.\\{letter}:", 0, 0x1 | 0x2, None, 3, 0, None)
        if h in (None, api.INVALID_HANDLE_VALUE):
            continue
        try:
            query = (w.DWORD * 3)(0, 0, 0)
            buf = ctypes.create_string_buffer(1024)
            got = w.DWORD()
            if not ioctl(h, IOCTL_STORAGE_QUERY_PROPERTY, byref(query), sizeof(query), buf, sizeof(buf), byref(got),
                         None):
                continue
            raw = buf.raw[:got.value]
        finally:
            api.close_handle(h)
        if kind == DRIVE_FIXED and not descriptor_removable(raw):
            continue   # interne Platte
        total = ctypes.c_ulonglong(0)
        free(f"{letter}:\\", None, byref(total), None)
        media = media_for(kind, raw, total.value)
        ident = (media.serial or f"{letter}:", media.kind)
        if ident not in seen:
            seen.add(ident)
            out.append(media)
    return out


class Registry:   # pragma: no cover - nur unter Windows
    """Werte unter ``HKU\\<SID>\\…\\RemovableStorageDevices`` (nur geladene Profile)."""

    def sids(self) -> list[str]:
        import winreg
        out, i = [], 0
        while True:
            try:
                out.append(winreg.EnumKey(winreg.HKEY_USERS, i))
            except OSError:
                return [s for s in out if s.startswith("S-1-5-21-") and not s.endswith("_Classes")]
            i += 1

    def loaded(self, sid: str) -> bool:
        import winreg
        try:
            winreg.OpenKey(winreg.HKEY_USERS, sid).Close()
            return True
        except OSError:
            return False

    def get(self, sid: str, sub: str, name: str) -> int | None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_USERS, rf"{sid}\{POLICY_KEY}{sub}") as k:
                return int(winreg.QueryValueEx(k, name)[0])
        except (OSError, ValueError):
            return None

    def set(self, sid: str, sub: str, name: str, value: int) -> None:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_USERS, rf"{sid}\{POLICY_KEY}{sub}", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)

    def delete(self, sid: str, sub: str, name: str) -> None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_USERS, rf"{sid}\{POLICY_KEY}{sub}", 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
        except OSError:
            pass


def release_everywhere() -> None:   # pragma: no cover - nur unter Windows
    """Deinstallation/Notfall: USB-Sperre in allen Profilen entfernen – nicht angemeldete Profile werden dafür kurz
    geladen (``reg load``), sonst bliebe ``Deny_All`` nach der Deinstallation bestehen."""
    import subprocess
    import winreg

    reg = Registry()
    usb = UsbWindows(registry=reg)
    loaded = set(reg.sids())
    usb.release_all(sorted(loaded))
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList") as k:
            n = winreg.QueryInfoKey(k)[0]
            profiles = [winreg.EnumKey(k, i) for i in range(n)]
    except OSError:
        return
    for sid in profiles:
        if not sid.startswith("S-1-5-21-") or sid in loaded:
            continue
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                rf"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\{sid}") as k:
                home = os.path.expandvars(winreg.QueryValueEx(k, "ProfileImagePath")[0])
        except OSError:
            continue
        hive, tmp = os.path.join(home, "NTUSER.DAT"), f"kidctl-{sid}"
        if not os.path.isfile(hive):
            continue
        if subprocess.run(["reg", "load", rf"HKU\{tmp}", hive], capture_output=True).returncode != 0:
            log.warning("Profil %s nicht ladbar – USB-Sperre bleibt dort bis zur nächsten Anmeldung mit KidCTL", sid)
            continue
        try:
            usb.release_all([tmp])
        finally:
            subprocess.run(["reg", "unload", rf"HKU\{tmp}"], capture_output=True)


RESTART_PREFIXES = {"DiskDrive": ("USBSTOR\\", "SD\\"), "CDROM": ("USBSTOR\\",), "WPD": ("USB\\",)}


@dataclass(frozen=True)
class PnpDevice:
    instance: str
    serial: str | None   # aus der Instanz-ID; None = nicht eindeutig
    phone: bool


def parse_pnputil(text: str, cls: str) -> list[PnpDevice]:
    """Instanz-IDs aus ``pnputil /enum-devices /connected /class <cls>`` (Ausgabe ist übersetzt – nur die Werte
    zählen). Nur USB-Speicher bzw. Handys, nie interne Platten."""
    out = []
    for line in text.splitlines():
        value = line.rpartition(":")[2].strip() if ":" in line else ""
        if not value.upper().startswith(RESTART_PREFIXES.get(cls, ())) or " " in value:
            continue
        out.append(PnpDevice(value, p.normalize_serial(value.rsplit("\\", 1)[-1]), cls == "WPD"))
    return out


def _pnputil(*args: str) -> subprocess.CompletedProcess:   # pragma: no cover - nur unter Windows
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "pnputil.exe")
    # nosemgrep: dangerous-subprocess-use-tainted-env-args – SystemRoot des Dienstes (LocalSystem), nur mit Admin änderbar
    return subprocess.run([exe, *args], capture_output=True, text=True, timeout=60,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def present_devices() -> list[PnpDevice]:   # pragma: no cover - nur unter Windows
    out = []
    for cls in RESTART_PREFIXES:
        r = _pnputil("/enum-devices", "/connected", "/class", cls)
        if r.returncode != 0:   # ältere Windows-10-Versionen ohne /connected: nicht steckende scheitern still
            r = _pnputil("/enum-devices", "/class", cls)
        out += parse_pnputil(r.stdout or "", cls) if r.returncode == 0 else []
    return out


def restart_device(instance: str) -> bool:   # pragma: no cover - nur unter Windows
    r = _pnputil("/restart-device", instance)
    if r.returncode != 0:
        log.warning("Gerät %s nicht neu gestartet: %s", instance, (r.stdout or r.stderr or "").strip()[-200:])
    return r.returncode == 0


def access(values: dict[tuple[str, str], int | None], phone: bool) -> bool:
    """Darf der Benutzer bei diesen Werten auf ein (neu angekommenes) Gerät zugreifen?"""
    if values.get(("", "Deny_All")) == 1:
        return False
    return not (phone and any(values.get((f"\\{c}", "Deny_Read")) == 1 for c in WPD_CLASSES))


def to_restart(changes: list[tuple[dict, dict]], present: list[PnpDevice]) -> list[str]:
    """Geräte, deren Zugriff sich für einen Benutzer ändert (``changes``: Werte vorher, nachher)."""
    return [dev.instance for dev in present
            if any(access(before, dev.phone) != access(after, dev.phone) for before, after in changes)]


def wanted(blocked: bool, devices: list[p.MediaDevice], allowed: set[str]) -> dict[tuple[str, str], int | None]:
    """Soll-Werte (Unterschlüssel, Name) -> Wert bzw. ``None`` = entfernen."""
    off = {("", "Deny_All"): None, **{(f"\\{c}", n): None for c in WPD_CLASSES for n in ("Deny_Read", "Deny_Write")}}
    if not blocked:
        return off
    only_allowed = bool(devices) and all(d.serial is not None and d.serial in allowed for d in devices)
    if not only_allowed:
        return {**off, ("", "Deny_All"): 1}
    return {**off, **{(f"\\{c}", n): 1 for c in WPD_CLASSES for n in ("Deny_Read", "Deny_Write")}}


class UsbWindows:
    def __init__(self, registry=None, scan=scan_drives, present=present_devices, restart=restart_device) -> None:
        self.reg = registry or Registry()
        self.scan, self.present, self.restart = scan, present, restart
        self.problems: list[str] = []
        self._state: dict[str, dict] = {}
        self.dirty = True   # nach dem Start einmal aufräumen, auch wenn niemand gesperrt ist

    def apply(self, kids: dict[str, bool], allowed: set[str], devices: list[p.MediaDevice]) -> None:
        """``kids`` = SID -> gesperrt? (alle Konten; nicht gesperrte werden aufgeräumt, wenn die Sperre von uns ist)."""
        self.problems = []
        self.dirty = any(kids.values())
        changes: list[tuple[dict, dict]] = []
        for sid, blocked in kids.items():
            if not self.reg.loaded(sid):
                self._state.pop(sid, None)
                continue
            if not blocked and not self.reg.get(sid, "", MARK):
                continue   # nie von uns gesperrt
            target = wanted(blocked, devices, allowed)
            if self._state.get(sid) == target:
                continue
            try:
                before = {k: self.reg.get(sid, *k) for k in target}
                for (sub, name), value in target.items():
                    if value is None:
                        self.reg.delete(sid, sub, name)
                    elif self.reg.get(sid, sub, name) != value:
                        self.reg.set(sid, sub, name, value)
                if blocked:
                    self.reg.set(sid, "", MARK, 1)
                else:
                    self.reg.delete(sid, "", MARK)
                self._state[sid] = target
                changes.append((before, target))
                log.info("USB-Datenträger für %s: %s", sid, "gesperrt" if target[("", "Deny_All")] else
                         "erlaubte Geräte frei" if blocked else "nicht gesperrt")
            except OSError as e:
                self.problems.append(f"{sid}: {e}")
        if any(access(b, ph) != access(a, ph) for b, a in changes for ph in (False, True)):
            self._restart(changes)

    def _restart(self, changes: list[tuple[dict, dict]]) -> None:
        """Steckende Geräte neu starten, damit Windows die geänderte Richtlinie anwendet."""
        try:
            present = self.present()
        except (OSError, subprocess.SubprocessError) as e:
            self.problems.append(f"Geräteliste: {e}")
            return
        for instance in to_restart(changes, present):
            log.info("Starte %s neu (USB-Sperre geändert)", instance)
            try:
                self.restart(instance)
            except (OSError, subprocess.SubprocessError) as e:
                self.problems.append(f"{instance}: {e}")

    def release_all(self, sids: list[str]) -> None:
        """Deinstallation/Notfall: in allen genannten (geladenen) Profilen eigene Werte entfernen."""
        self._state.clear()
        self.apply({sid: False for sid in sids}, set(), [])

    def forget(self) -> None:
        """Nach der Integritätsprüfung: Soll-Werte beim nächsten Takt neu schreiben."""
        self._state.clear()

    def check(self, kids: dict[str, bool]) -> list[str]:
        """Abweichungen der Registry vom zuletzt geschriebenen Stand (z. B. gelöscht)."""
        out = list(self.problems)
        for sid, target in self._state.items():
            if not kids.get(sid) or not self.reg.loaded(sid):
                continue
            for (sub, name), value in target.items():
                if value is not None and self.reg.get(sid, sub, name) != value:
                    out.append(f"{sid}: {name}{sub} fehlt")
        return out
