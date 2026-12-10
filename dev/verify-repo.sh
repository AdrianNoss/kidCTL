#!/usr/bin/env bash
# Signiertes Paket-Repo (entpacktes Release-Asset kidctl-repo-<Version>.tar.zst) prüfen, bevor es ins Image kommt.
#
#   dev/verify-repo.sh <REPO-ORDNER> <VERSION>
#
# Vertrauensanker liegen fest im Git: packaging/repo/kidctl-repo.fpr (GPG-Fingerabdruck des Repo-Schlüssels) und
# packaging/windows/update-key.pub (Ed25519, Windows-Updates). Der Image-Workflow ruft das Skript nur so auf.
# Nur für lokale Tests mit Wegwerfschlüssel (dev/image-smoke.sh, Stufe 5D): KIDCTL_TEST_FPR=<40 Hex> und
# KIDCTL_TEST_UPDATE_KEY=<Datei mit 64 Hex>; in GitHub Actions werden beide verweigert.
#
# Geprüft (jeder Fehler → Exit 1):
# - Repo-Schlüssel kidctl-repo.asc: genau ein Hauptschlüssel, Fingerabdruck = Anker
# - Pacman: Signatur von kidctl.db/kidctl.files und jedem Paket; Einträge der DB zeigen auf vorhandene Dateien
#   mit passender SHA-256
# - APT: InRelease und Release.gpg; Packages laut InRelease; jede .deb laut Packages (Größe, SHA-256)
# - RPM: repomd.xml.asc; primary.xml laut repomd.xml; jede .rpm laut primary.xml und mit eigener Signatur
# - Windows: latest.json gegen den Ed25519-Schlüssel (Prüffunktion des Agenten), SHA-256 des Installers
# - Version überall = <VERSION> (Pacman, deb, rpm, Windows); Pakete kidctl, kidctl-plasma, kidctl-gnome vollständig
# - Nur Dateien, Ordner und relative Symlinks innerhalb des Repos
# Braucht: gpg, gpgv, rpmkeys (Paket rpm), zstd, tar, python3.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
export LC_ALL=C
die() { echo "::error::verify-repo: $*" >&2; exit 1; }

REPO="${1:-}"; VER="${2:-}"
[[ -n "$REPO" && -n "$VER" ]] || { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[[ -d "$REPO" ]] || die "Repo-Ordner fehlt: $REPO"
[[ "$VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "Version ungültig: $VER (nur X.Y.Z)"
REPO="$(cd "$REPO" && pwd)"
for t in gpg gpgv rpm rpmkeys zstd tar python3; do command -v "$t" >/dev/null || die "Werkzeug fehlt: $t"; done

# ---- Vertrauensanker ----
if [[ -n "${KIDCTL_TEST_FPR:-}${KIDCTL_TEST_UPDATE_KEY:-}" ]]; then
  [[ "${GITHUB_ACTIONS:-}" != true ]] || die "KIDCTL_TEST_* ist in GitHub Actions nicht erlaubt"
  FPR="${KIDCTL_TEST_FPR:-}"; UPDATE_KEY="${KIDCTL_TEST_UPDATE_KEY:-}"
  [[ -n "$FPR" && -n "$UPDATE_KEY" ]] || die "KIDCTL_TEST_FPR und KIDCTL_TEST_UPDATE_KEY nur zusammen"
  echo "TEST-MODUS: Fingerabdruck $FPR, Update-Schlüssel $UPDATE_KEY (nicht die festen Anker)"
else
  [[ -f "$ROOT/packaging/repo/kidctl-repo.fpr" ]] \
    || die "packaging/repo/kidctl-repo.fpr fehlt (fester Repo-Fingerabdruck, Stufe 2) – kein Image ohne Anker"
  FPR="$(tr -d ' \n' < "$ROOT/packaging/repo/kidctl-repo.fpr")"
  UPDATE_KEY="$ROOT/packaging/windows/update-key.pub"
fi
FPR="${FPR^^}"
[[ "$FPR" =~ ^[0-9A-F]{40}$ ]] || die "Fingerabdruck ungültig (40 Hex erwartet): $FPR"
if [[ ! -f "$UPDATE_KEY" ]] || ! grep -qxE '[0-9a-f]{64}' "$UPDATE_KEY"; then die "Update-Schlüssel fehlt/ungültig: $UPDATE_KEY"; fi

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fail=0
bad() { echo "FEHLER: $*" >&2; fail=1; }

# ---- Dateiarten: nur Dateien, Ordner, relative Symlinks innerhalb des Repos ----
odd="$(find "$REPO" ! -type f ! -type d ! -type l -printf '%P\n')"
[[ -z "$odd" ]] || bad "unerlaubte Dateiarten: $odd"
while IFS= read -r -d '' l; do
  target="$(readlink "$l")"
  rel="${l#"$REPO"/}"
  if [[ "$target" == /* || "$target" == *..* ]]; then bad "Symlink zeigt aus dem Repo: $rel -> $target"; continue; fi
  [[ -f "$(dirname "$l")/$target" && ! -L "$(dirname "$l")/$target" ]] || bad "Symlink ohne Ziel: $rel -> $target"
done < <(find "$REPO" -type l -print0)

# ---- Repo-Schlüssel ----
[[ -f "$REPO/kidctl-repo.asc" ]] || die "kidctl-repo.asc fehlt im Repo"
export GNUPGHOME="$tmp/gnupg"; mkdir -m 700 "$GNUPGHOME"
gpg --batch --quiet --import "$REPO/kidctl-repo.asc" 2>/dev/null || die "kidctl-repo.asc nicht lesbar"
pubs="$(gpg --batch --with-colons --list-keys | awk -F: '/^pub:/ {n++} END {print n+0}')"
got="$(gpg --batch --with-colons --list-keys | awk -F: '/^pub:/ {p=1; next} p && /^fpr:/ {print $10; exit}')"
[[ "$pubs" == 1 ]] || die "kidctl-repo.asc enthält $pubs Hauptschlüssel (erwartet 1)"
[[ "$got" == "$FPR" ]] || die "Fingerabdruck von kidctl-repo.asc passt nicht: $got ≠ $FPR"
gpg --batch --export "$FPR" > "$tmp/keyring.gpg"
echo "ok  Repo-Schlüssel $FPR"

# Signatur prüfen: gültig UND vom Hauptschlüssel $FPR (letztes Feld von VALIDSIG)
sigok() {   # sigok <Signatur> [<Datei>]
  gpgv --keyring "$tmp/keyring.gpg" --status-fd 1 "$@" 2>/dev/null \
    | awk -v f="$FPR" '$2 == "VALIDSIG" && $NF == f {ok=1} $2 ~ /^(BADSIG|ERRSIG|EXPKEYSIG|REVKEYSIG)$/ {ok=0; exit} END {exit !ok}'
}

# ---- Pacman ----
for f in "$REPO"/kidctl.db.tar.zst "$REPO"/kidctl.files.tar.zst "$REPO"/*.pkg.tar.zst; do
  [[ -f "$f" ]] || { bad "fehlt: ${f#"$REPO"/}"; continue; }
  if [[ -f "$f.sig" ]] && sigok "$f.sig" "$f"; then echo "ok  Signatur ${f#"$REPO"/}"; else bad "Signatur ungültig/fehlt: ${f#"$REPO"/}"; fi
done
mkdir "$tmp/pacdb"
tar --zstd -xf "$REPO/kidctl.db.tar.zst" -C "$tmp/pacdb" || bad "kidctl.db.tar.zst nicht lesbar"

# ---- APT ----
D="$REPO/deb/dists/stable"
if [[ -f "$D/InRelease" ]] && sigok "$D/InRelease" && gpgv --keyring "$tmp/keyring.gpg" --output "$tmp/InRelease.txt" "$D/InRelease" 2>/dev/null; then
  echo "ok  Signatur deb/dists/stable/InRelease"
else
  bad "InRelease ungültig/fehlt"; : > "$tmp/InRelease.txt"
fi
if [[ -f "$D/Release.gpg" && -f "$D/Release" ]] && sigok "$D/Release.gpg" "$D/Release"; then
  echo "ok  Signatur deb/dists/stable/Release.gpg"
else
  bad "Release.gpg ungültig/fehlt"
fi

# ---- RPM ----
R="$REPO/rpm/repodata"
if [[ -f "$R/repomd.xml.asc" ]] && sigok "$R/repomd.xml.asc" "$R/repomd.xml"; then
  echo "ok  Signatur rpm/repodata/repomd.xml.asc"
else
  bad "repomd.xml.asc ungültig/fehlt"
fi
rpm --dbpath "$tmp/rpmdb" --initdb
rpmkeys --dbpath "$tmp/rpmdb" --import "$REPO/kidctl-repo.asc"
for f in "$REPO"/rpm/*.rpm; do
  [[ -f "$f" ]] || { bad "keine .rpm im Repo"; break; }
  out="$(rpmkeys --dbpath "$tmp/rpmdb" --checksig -v "$f" 2>&1 || true)"
  # Signatur muss vorhanden UND gültig sein (ohne Signatur meldet rpm nur „digests OK“)
  if grep -qiE 'signature.*: *OK' <<< "$out" && ! grep -qiE 'BAD|NOKEY|NOT OK|NOTTRUSTED' <<< "$out"; then
    echo "ok  Signatur ${f#"$REPO"/}"
  else
    bad "RPM-Signatur ungültig/fehlt: ${f#"$REPO"/}"
  fi
done

# ---- Indizes, Versionen, Windows (Python, ohne Code aus dem Repo-Ordner) ----
python3 -I - "$REPO" "$VER" "$tmp" "$UPDATE_KEY" "$ROOT" <<'PY' || fail=1
import hashlib, re, subprocess, sys, xml.etree.ElementTree as ET
from pathlib import Path

repo, ver, tmp, keyfile, root = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5])
sys.path[:0] = [str(root / "agent"), str(root / "common")]
from kidctl_agent.win.update import parse_manifest   # dieselbe Prüfung wie auf dem Kinderrechner

errors = []
def err(msg): errors.append(msg); print("FEHLER:", msg, file=sys.stderr)
def sha256(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()
def inside(base: Path, rel: str) -> Path | None:
    p = (base / rel).resolve()
    return p if p.is_relative_to(repo) and p.is_file() else None
WANT = {"kidctl", "kidctl-plasma", "kidctl-gnome"}

# Pacman-DB
names = set()
for desc in sorted((tmp / "pacdb").glob("*/desc")):
    fields = dict(re.findall(r"%([A-Z0-9]+)%\n([^\n]*)", desc.read_text()))
    name, fver, fname = fields.get("NAME"), fields.get("VERSION", ""), fields.get("FILENAME", "")
    names.add(name)
    if not re.fullmatch(re.escape(ver) + r"-\d+", fver): err(f"pacman {name}: Version {fver} ≠ {ver}")
    p = inside(repo, fname)
    if not p: err(f"pacman-DB zeigt auf fehlende Datei {fname}")
    elif sha256(p) != fields.get("SHA256SUM"): err(f"pacman {fname}: SHA-256 passt nicht zur DB")
if not WANT <= names: err(f"pacman-DB unvollständig: {sorted(names)}")
print(f"ok  pacman-DB: {len(names)} Pakete, Version {ver}")

# APT: InRelease → Packages → .deb
deb = repo / "deb"; dist = deb / "dists/stable"
body = (tmp / "InRelease.txt").read_text() if (tmp / "InRelease.txt").exists() else ""
sums = re.findall(r"^ ([0-9a-f]{64}) +(\d+) (\S+)$", body.split("SHA256:", 1)[-1], re.M) if "SHA256:" in body else []
if not any(n == "main/binary-amd64/Packages" for _, _, n in sums): err("InRelease ohne SHA256 für Packages")
for h, size, n in sums:
    p = inside(dist, n)
    if p is None: err(f"InRelease nennt fehlende Datei {n}")
    elif p.stat().st_size != int(size) or sha256(p) != h: err(f"APT {n}: Größe/SHA-256 passt nicht zu InRelease")
names = set()
pk = dist / "main/binary-amd64/Packages"
for stanza in (pk.read_text().strip().split("\n\n") if pk.is_file() else []):
    f = dict(re.findall(r"^([A-Za-z0-9-]+): (.*)$", stanza, re.M))
    names.add(f.get("Package"))
    if not re.fullmatch(re.escape(ver) + r"-\d+", f.get("Version", "")): err(f"deb {f.get('Package')}: Version {f.get('Version')} ≠ {ver}")
    p = inside(deb, f.get("Filename", ""))
    if not p: err(f"Packages zeigt auf fehlende Datei {f.get('Filename')}")
    elif p.stat().st_size != int(f.get("Size", -1)) or sha256(p) != f.get("SHA256"): err(f"deb {f.get('Filename')}: Größe/SHA-256 passt nicht")
if not WANT <= names: err(f"APT unvollständig: {sorted(names)}")
print(f"ok  APT: {len(names)} Pakete, Version {ver}")

# RPM: repomd.xml → primary → .rpm
NS = {"r": "http://linux.duke.edu/metadata/repo", "c": "http://linux.duke.edu/metadata/common"}
rpmdir = repo / "rpm"; names = set()
try:
    md = ET.parse(rpmdir / "repodata/repomd.xml").getroot()
    for d in md.findall("r:data", NS):
        href = d.find("r:location", NS).get("href"); cs = d.find("r:checksum", NS)
        p = inside(rpmdir, href)
        if not p: err(f"repomd.xml nennt fehlende Datei {href}"); continue
        if cs.get("type") != "sha256" or sha256(p) != cs.text: err(f"RPM {href}: SHA-256 passt nicht zu repomd.xml")
        if d.get("type") == "primary":
            xml = subprocess.run(["zstd", "-dc", str(p)], capture_output=True, check=True).stdout if href.endswith(".zst") else p.read_bytes()
            for pkg in ET.fromstring(xml).findall("c:package", NS):
                name = pkg.findtext("c:name", namespaces=NS); names.add(name)
                v = pkg.find("c:version", NS).get("ver")
                if v != ver: err(f"rpm {name}: Version {v} ≠ {ver}")
                loc = pkg.find("c:location", NS).get("href"); cs2 = pkg.find("c:checksum", NS)
                q = inside(rpmdir, loc)
                if not q: err(f"primary.xml zeigt auf fehlende Datei {loc}")
                elif cs2.get("type") != "sha256" or sha256(q) != cs2.text: err(f"rpm {loc}: SHA-256 passt nicht")
except (OSError, ET.ParseError, AttributeError, subprocess.CalledProcessError) as e:
    err(f"RPM-Metadaten nicht lesbar: {e}")
if not WANT <= names: err(f"RPM unvollständig: {sorted(names)}")
print(f"ok  RPM: {len(names)} Pakete, Version {ver}")

# Windows
win = repo / "windows"
try:
    m = parse_manifest((win / "latest.json").read_bytes(), (win / "latest.json.sig").read_bytes(),
                       bytes.fromhex(keyfile.read_text().strip()))
    if m["version"] != ver: err(f"latest.json: Version {m['version']} ≠ {ver}")
    p = inside(win, m["file"])
    if not p: err(f"latest.json zeigt auf fehlenden Installer {m['file']}")
    elif sha256(p) != m["sha256"]: err(f"{m['file']}: SHA-256 passt nicht zu latest.json")
    else: print(f"ok  Windows: latest.json signiert, {m['file']} SHA-256 ok")
except (OSError, ValueError) as e:
    err(f"Windows: latest.json ungültig: {e}")
sys.exit(1 if errors else 0)
PY

(( fail == 0 )) || die "Repo-Prüfung fehlgeschlagen"
echo "Repo geprüft: Version $VER, Schlüssel $FPR"
