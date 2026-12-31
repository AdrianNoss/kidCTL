"""USB-Datenträger unter Linux sperren (außer erlaubten Geräten der Familie).

- **Einbinden** (udisks2, KDE und GNOME): Das Paket liefert die polkit-Regel ``49-kidctl-media.rules``. Sie fragt für
  Einbinden, Abbilder (``loop-setup``) und Entsperren das Prüfprogramm ``kidctl-media-check`` mit Benutzer und
  Seriennummer des Laufwerks. Das liest die Sperrliste ``/run/kidctl/usb-policy``, die der Agent hier schreibt
  (``block <user>`` / ``allow <SERIENNUMMER>``). Fehlt die Datei, ist alles erlaubt (kein Aussperren).
- **Erlaubte Geräte** bindet der Agent ``noexec,nosuid,nodev`` neu ein; fremde Geräte unter dem Einhängepunkt eines
  gesperrten Kindes (z. B. vor dem Einschalten eingehängt) werden ausgehängt (belegt: nur lesen, nicht ausführbar).
  Über PID 1 (``nsenter``), weil der Agent einen eigenen Mount-Namespace hat (systemd-Härtung).
- **Handys/Kameras** (MTP/PTP) laufen nicht über udisks2: logind gibt dem Benutzer der aktiven Sitzung Zugriff auf die
  Gerätedatei (ACL). Der Agent entzieht gesperrten Kindern dieses Recht und beendet ihre Prozesse, die das Gerät
  schon geöffnet haben (gvfs-mtp, kio-mtp).
- Erkennung über sysfs und die udev-Datenbank (``/run/udev/data``), ohne zusätzliche Abhängigkeiten.
"""

from __future__ import annotations

import logging
import os
import re
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from kidctl_common import protocol as p

from .loginlock import RUN_DIR

log = logging.getLogger("kidctl.usb")

POLICY_FILE = "usb-policy"
MEDIA_DIRS = ("/run/media/", "/media/")
SKIP_BLOCK = ("loop", "ram", "zram", "dm-", "md", "nbd", "zd")
MTP_PROPS = ("ID_MTP_DEVICE", "ID_GPHOTO2", "ID_MEDIA_PLAYER")


def _run(*cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20)


def udev_props(path: Path) -> dict[str, str]:
    """``E:``-Zeilen eines Eintrags der udev-Datenbank."""
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return {}
    return dict(line[2:].split("=", 1) for line in text.splitlines() if line.startswith("E:") and "=" in line)


def _read(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def _clean(value: str) -> str:
    return value.replace("_", " ").strip()


@dataclass(frozen=True)
class Found:
    node: str                 # /dev/sdb, /dev/bus/usb/001/007
    media: p.MediaDevice


def block_devices(sys_root: Path = Path("/sys"), udev: Path = Path("/run/udev/data")) -> list[Found]:
    """Wechseldatenträger: USB (auch Festplatten, die ``removable=0`` melden), SD/MMC, CD/DVD."""
    out = []
    try:
        names = sorted(os.listdir(sys_root / "block"))
    except OSError:
        return out
    for name in names:
        if name.startswith(SKIP_BLOCK):
            continue
        base = sys_root / "block" / name
        majmin = _read(base / "dev")
        props = udev_props(udev / f"b{majmin}") if majmin else {}
        bus = props.get("ID_BUS", "")
        if name.startswith("sr"):
            kind = "optical"
        elif name.startswith("mmcblk") or props.get("ID_DRIVE_FLASH_SD") == "1":
            kind = "card"
        elif bus == "usb" or "-usb-" in props.get("ID_PATH", ""):
            kind = "disk"
        else:
            continue   # interne Platten (SATA, NVMe) sind nie gemeint
        size = _read(base / "size")
        if size == "0" or (kind == "optical" and props.get("ID_CDROM_MEDIA") != "1"):
            continue   # leeres Laufwerk (keine Scheibe, leerer Kartenleser) – nichts zu sperren oder zu melden
        serial = props.get("ID_SERIAL_SHORT") or (_read(base / "device" / "serial") if kind == "card" else "")
        out.append(Found(f"/dev/{name}", p.MediaDevice(
            serial=p.normalize_serial(serial), kind=kind, vendor=_clean(props.get("ID_VENDOR", ""))[:64],
            model=_clean(props.get("ID_MODEL", ""))[:128], size_bytes=int(size) * 512 if size.isdigit() else 0)))
    return out


def phone_devices(sys_root: Path = Path("/sys"), udev: Path = Path("/run/udev/data")) -> list[Found]:
    """Handys/Kameras (MTP/PTP) laut udev."""
    out = []
    root = sys_root / "bus" / "usb" / "devices"
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for name in names:
        if ":" in name:   # Interfaces, nicht Geräte
            continue
        base = root / name
        bus, dev = _read(base / "busnum"), _read(base / "devnum")
        majmin = _read(base / "dev")
        if not (bus.isdigit() and dev.isdigit() and majmin):
            continue
        props = udev_props(udev / f"c{majmin}")
        if not any(props.get(k) for k in MTP_PROPS):
            continue
        out.append(Found(f"/dev/bus/usb/{int(bus):03d}/{int(dev):03d}", p.MediaDevice(
            serial=p.normalize_serial(_read(base / "serial") or props.get("ID_SERIAL_SHORT", "")), kind="phone",
            vendor=_clean(props.get("ID_VENDOR_FROM_DATABASE") or props.get("ID_VENDOR", ""))[:64],
            model=_clean(props.get("ID_MODEL_FROM_DATABASE") or props.get("ID_MODEL", ""))[:128])))
    return out


def disk_of(source: str, sys_root: Path = Path("/sys")) -> str:
    """Gerät zu einer Einhänge-Quelle: Partition -> Laufwerk, entschlüsseltes Gerät (dm-*) -> Laufwerk darunter."""
    try:
        name = os.path.basename(os.path.realpath(source)) if source.startswith("/dev/") else ""
    except OSError:
        return source
    for _ in range(4):
        base = sys_root / "class" / "block" / name
        slaves = sorted(os.listdir(base / "slaves")) if (base / "slaves").is_dir() else []
        if name.startswith("dm-") and slaves:
            name = slaves[0]
        elif (base / "partition").exists():
            name = os.path.basename(os.path.realpath(base / ".."))
        else:
            break
    return f"/dev/{name}" if name else source


def policy_text(blocked: set[str], allowed: set[str]) -> str:
    """Eine Zeile je Eintrag; Seriennummern in anderem Format fallen weg."""
    allowed = {s for s in allowed if re.fullmatch(p.USB_SERIAL_PATTERN, s)}
    lines = ["# kidctl: USB-Datenträger (vom Agenten geschrieben, siehe kidctl-media-check)"]
    lines += [f"block {u}" for u in sorted(blocked)] + [f"allow {s}" for s in sorted(allowed)]
    return "\n".join(lines) + "\n"


def write_policy(blocked: set[str], allowed: set[str], run_dir: Path = RUN_DIR) -> bool:
    """Sperrliste atomar schreiben (root 0644, polkitd liest sie). True bei Änderung."""
    path = run_dir / POLICY_FILE
    text = policy_text(blocked, allowed)
    if _read(path) + "\n" == text:
        return False
    run_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=run_dir, prefix=".usb-")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
    return True


def parse_mountinfo(text: str) -> list[tuple[str, str, set[str]]]:
    """(Einhängepunkt, Quelle, Optionen) aus ``/proc/self/mountinfo``."""
    out = []
    for line in text.splitlines():
        left, _, right = line.partition(" - ")
        fields, rest = left.split(), right.split()
        if len(fields) < 6 or len(rest) < 2:
            continue
        point = fields[4].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
        out.append((point, rest[1], set(fields[5].split(","))))
    return out


def owner_of(point: str) -> str | None:
    """Benutzer eines udisks2-Einhängepunkts (``/run/media/<user>/…`` bzw. ``/media/<user>/…``)."""
    for d in MEDIA_DIRS:
        if point.startswith(d):
            user = point[len(d):].split("/", 1)[0]
            return user or None
    return None


class UsbLinux:
    """Durchsetzung je Takt. ``scan()`` liefert die angeschlossenen Geräte (Block + Handys)."""

    def __init__(self, run=_run, scan=None, mountinfo=lambda: Path("/proc/self/mountinfo").read_text(),
                 run_dir: Path | None = None, pids_of=None, kill=os.kill, disk_of=disk_of) -> None:
        self.run, self.mountinfo, self.kill, self.disk_of = run, mountinfo, kill, disk_of
        self.scan = scan or (lambda: block_devices() + phone_devices())
        self.run_dir = run_dir or RUN_DIR
        self.pids_of = pids_of
        self.problems: list[str] = []
        self._stuck: set[str] = set()   # belegte fremde Einhängepunkte: nur einmal warnen, still weiter versuchen

    def apply(self, blocked: set[str], allowed: set[str], active: dict[str, int], found: list[Found]) -> None:
        """``blocked`` = gesperrte Kinder, ``allowed`` = erlaubte Seriennummern, ``active`` = Kinder mit aktiver
        Sitzung (User -> UID)."""
        self.problems = []
        try:
            write_policy(blocked, allowed, self.run_dir)
        except OSError as e:
            self.problems.append(f"Sperrliste nicht schreibbar: {e}")
        if not blocked:
            self._stuck.clear()
            return
        serial_of = {f.node: f.media.serial for f in found}
        self._mounts(blocked, allowed, serial_of)
        for f in found:
            if f.media.kind == "phone" and f.media.serial not in allowed:
                for user, uid in active.items():
                    if user in blocked:
                        self._revoke(f.node, user, uid)

    def _mounts(self, blocked: set[str], allowed: set[str], serial_of: dict[str, str | None]) -> None:
        try:
            mounts = parse_mountinfo(self.mountinfo())
        except OSError:
            return
        self._stuck &= {m[0] for m in mounts}
        for point, source, opts in mounts:
            user = owner_of(point)
            if user not in blocked:
                continue
            serial = serial_of.get(source) or serial_of.get(self.disk_of(source))
            if serial is not None and serial in allowed:
                if not {"noexec", "nosuid", "nodev"} <= opts:
                    self._ns("mount", "-o", "remount,noexec,nosuid,nodev", point)
                continue
            quiet = point in self._stuck
            if not quiet:
                log.warning("Datenträger %s unter %s ist für %s nicht erlaubt – aushängen", source, point, user)
            if self._ns("umount", point, quiet=quiet).returncode == 0:
                self._stuck.discard(point)
                continue
            self._stuck.add(point)   # belegt: wenigstens nur lesen, nicht ausführbar
            if not {"ro", "noexec", "nosuid", "nodev"} <= opts:
                self._ns("mount", "-o", "remount,ro,noexec,nosuid,nodev", point)

    def _ns(self, *cmd: str, quiet: bool = False) -> subprocess.CompletedProcess:
        r = self.run("nsenter", "-t", "1", "-m", "--", *cmd)
        if r.returncode != 0 and not quiet:
            log.warning("%s: %s", " ".join(cmd), (r.stderr or "").strip()[:200])
        return r

    def _revoke(self, node: str, user: str, uid: int) -> None:
        """Zugriff des Kindes auf die Gerätedatei entziehen und offene Zugriffe beenden."""
        r = self.run("getfacl", "-cp", node)
        if r.returncode == 0 and f"user:{user}:" in (r.stdout or ""):
            log.info("Handy/Kamera %s: Zugriff von %s entzogen", node, user)
            self.run("setfacl", "-x", f"u:{user}", node)
        for pid in (self.pids_of(uid) if self.pids_of else ()):
            try:
                if any(os.readlink(f"/proc/{pid}/fd/{fd}") == node for fd in os.listdir(f"/proc/{pid}/fd")):
                    log.info("Beende Prozess %s von %s (Zugriff auf %s)", pid, user, node)
                    self.kill(pid, signal.SIGTERM)
            except OSError:
                continue
