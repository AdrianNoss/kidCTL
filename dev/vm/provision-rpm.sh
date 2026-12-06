#!/usr/bin/env bash
# Provisionierung der RPM-Test-VMs (läuft IN der VM als root, per cloud-init beim ersten Start).
# Variante aus KIDCTL_VM_VARIANT (setzt vm.sh):
#   fedora-kde   Fedora + KDE Plasma (wie die KDE-Edition), firewalld
#   fedora-ws    Fedora Workstation (GNOME, GDM), firewalld
#   tumbleweed   openSUSE Tumbleweed + KDE Plasma (SDDM), firewalld
#   leap16       openSUSE Leap 16 ohne Oberfläche (Stichprobe: Installation, Kopplung, Kontingent, DNS-Filter)
# SELinux bleibt, wie es das Image mitbringt (Enforcing). Deutsche Sprache/Tastatur. Ohne --apply nur Dry-Run.
set -euo pipefail

APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1
MARKER=/var/lib/kidctl-vm/provisioned
VARIANT="${KIDCTL_VM_VARIANT:-}"

run() {
  if (( APPLY )); then "$@"; else printf '[dry-run]'; printf ' %q' "$@"; echo; fi
}

echo "== kidctl-VM-Provisionierung $VARIANT ($(date -Is)) =="
if [[ -f "$MARKER" ]]; then
  echo "Bereits provisioniert ($MARKER) – nichts zu tun."
  exit 0
fi

TOOLS=(vim htop less policycoreutils-python-utils setroubleshoot-server audit firewalld nftables)
case "$VARIANT" in
  fedora-kde)
    run dnf -y upgrade --refresh
    run dnf -y install @kde-desktop-environment firefox glibc-langpack-de langpacks-de "${TOOLS[@]}"
    # Ersteinrichtung (legt sonst einen ersten Benutzer an) – admin/kind kommen aus cloud-init
    run systemctl disable plasma-setup.service ;;
  fedora-ws)
    run dnf -y upgrade --refresh
    run dnf -y install @workstation-product-environment firefox glibc-langpack-de langpacks-de "${TOOLS[@]}" ;;
  tumbleweed)
    run zypper -n --gpg-auto-import-keys refresh
    run zypper -n dup
    run zypper -n install -t pattern kde kde_plasma
    run zypper -n install sddm MozillaFirefox glibc-locale vim htop less policycoreutils-python-utils audit \
      firewalld nftables ;;
  leap16)
    run zypper -n --gpg-auto-import-keys refresh
    run zypper -n update
    run zypper -n install glibc-locale vim htop less policycoreutils-python-utils audit firewalld nftables ;;
  *) echo "Unbekannte Variante: '$VARIANT'" >&2; exit 1 ;;
esac

run localectl set-locale LANG=de_DE.UTF-8
run localectl set-keymap de
run systemctl enable --now firewalld auditd
if [[ "$VARIANT" == leap16 ]]; then
  run systemctl set-default multi-user.target
else
  run systemctl set-default graphical.target
fi

run mkdir -p "$(dirname "$MARKER")"
run touch "$MARKER"
echo "== Provisionierung abgeschlossen ($(getenforce 2>/dev/null || echo 'SELinux?')) – Neustart aktiviert die Oberfläche =="
