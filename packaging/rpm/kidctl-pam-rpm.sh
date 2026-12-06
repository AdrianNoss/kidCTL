#!/usr/bin/env bash
# PAM-Login-Sperre für kidctl auf Fedora (authselect) und openSUSE (pam-config) ein-/austragen.
#
#   kidctl-pam.sh status
#   kidctl-pam.sh install [--apply]   Block (neu) setzen – idempotent, auch nach Updates
#   kidctl-pam.sh remove  [--apply]
#
# Ohne --apply nur Dry-Run. Der Block steht jeweils VOR den übrigen account-Zeilen: Fedora hat dort
# „sufficient pam_localuser.so“, das die Prüfung für lokale User sonst vor der Sperre beendete.
#
# Fedora: eigenes authselect-Profil custom/kidctl auf Basis des bisherigen Profils (Funktionen bleiben), Block in
#   system-auth und password-auth. Vorheriger Stand in /var/lib/kidctl/authselect.prev; „remove“ wählt ihn wieder.
#   authselect verwaltet auch /etc/nsswitch.conf: Das Profil lässt dort „resolve“ in der hosts-Zeile weg
#   (Namensauflösung über Port 53 für den DNS-Filter, wie kidctl-nsswitch.sh auf anderen Systemen).
#   Ohne authselect-Verwaltung (authselect opt-out): Block direkt in /etc/pam.d/system-auth und password-auth.
# openSUSE: pam-config kennt pam_listfile/pam_echo nicht. /etc/pam.d/common-account (sonst Verweis auf das von
#   pam-config verwaltete common-account-pc) wird eine kleine Hülle: kidctl-Block, dann „include common-account-pc“
#   – Änderungen per pam-config wirken weiter. „remove“ stellt den Verweis wieder her.
set -euo pipefail

BEGIN="# kidctl begin – Login-Sperre Bildschirmzeit (verwaltet von kidctl-pam.sh)"
END="# kidctl end"
GDM_SERVICES="gdm-password:gdm-autologin:gdm-fingerprint:gdm-smartcard"
BLOCK="$BEGIN
account    [success=4 default=ignore]  pam_listfile.so onerr=succeed item=user sense=deny file=/run/kidctl/locked-users
account    [success=1 default=ignore]  pam_succeed_if.so quiet service notin $GDM_SERVICES
account    requisite                   pam_nologin.so file=/run/kidctl/locked-message
account    optional                    pam_echo.so file=/run/kidctl/locked-message
account    requisite                   pam_deny.so
$END"

ROOT="${KIDCTL_PAM_ROOT:-}"            # nur für Tests: alternatives Wurzelverzeichnis
PAMD="$ROOT/etc/pam.d"
AUTHSELECT_DIR="$ROOT/etc/authselect"
PROFILE_DIR="$AUTHSELECT_DIR/custom/kidctl"
PREV="$ROOT/var/lib/kidctl/authselect.prev"
SUSE_PC="common-account-pc"

APPLY=0
CMD="${1:-}"
[[ "${2:-}" == "--apply" ]] && APPLY=1
die() { echo "Fehler: $*" >&2; exit 1; }
run() { if (( APPLY )); then "$@"; else printf '[dry-run]'; printf ' %q' "$@"; echo; fi; }

strip_block() { awk -v b="$BEGIN" -v e="$END" '$0==b{skip=1} !skip{print} $0==e{skip=0}' "$1"; }

# Block vor der ersten account-Zeile einfügen (Datei ohne alten Block)
with_block() {
  strip_block "$1" | awk -v block="$BLOCK" '
    !done && /^[[:space:]]*-?account[[:space:]]/ { print block; done=1 }
    { print }
    END { if (!done) { print "keine account-Zeile gefunden" > "/dev/stderr"; exit 1 } }'
}

write_file() {   # Inhalt $2 nach $1 (Rechte/Kontext der alten Datei bleiben, Sicherung .kidctl.bak)
  local path="$1" new="$2"
  if [[ -f "$path" ]] && diff -q "$path" <(printf '%s\n' "$new") >/dev/null; then return; fi
  [[ -f "$path" ]] && { diff -u --label "$path (alt)" --label "$path (neu)" "$path" <(printf '%s\n' "$new") || true; }
  if (( APPLY )); then
    [[ -f "$path" && ! -L "$path" && ! -e "$path.kidctl.bak" ]] && cp -a "$path" "$path.kidctl.bak"
    local tmp; tmp="$(mktemp "$path.XXXXXX")"
    printf '%s\n' "$new" > "$tmp"
    chmod 644 "$tmp"
    mv -f "$tmp" "$path"
    command -v restorecon >/dev/null && restorecon "$path" 2>/dev/null || true
  else
    [[ -f "$path" ]] || { echo "[dry-run] schreibe $path:"; printf '%s\n' "$new" | sed 's/^/    /'; }
  fi
}

family() {
  if [[ -n "${KIDCTL_PAM_FAMILY:-}" ]]; then echo "$KIDCTL_PAM_FAMILY"
  elif [[ -e "$PAMD/$SUSE_PC" ]] || command -v pam-config >/dev/null 2>&1 || [[ -x /usr/sbin/pam-config ]]; then echo suse
  elif command -v authselect >/dev/null 2>&1 && authselect check >/dev/null 2>&1; then echo authselect
  elif [[ -e "$PAMD/system-auth" ]]; then echo fedora-plain
  else die "weder authselect, pam-config noch /etc/pam.d/system-auth gefunden"; fi
}

# ---------- Fedora: authselect ----------

authselect_install() {
  local current profile features
  current="$(authselect current --raw 2>/dev/null)" || die "authselect current fehlgeschlagen"
  profile="${current%% *}"; features="${current#"$profile"}"
  if [[ "$profile" == custom/kidctl ]]; then
    [[ -f "$PREV" ]] || die "Profil custom/kidctl aktiv, aber $PREV fehlt"
    profile="$(awk '{print $1; exit}' "$PREV")"
  elif (( APPLY )); then
    mkdir -p "$(dirname "$PREV")"
    printf '%s\n' "$current" > "$PREV"
  else
    echo "[dry-run] bisheriges Profil merken: $current -> $PREV"
  fi
  # Profil bei jeder Installation neu aus dem Basisprofil erzeugen (übernimmt dessen Updates)
  run rm -rf "$PROFILE_DIR"
  run authselect create-profile kidctl --base-on="$profile" --symlink-meta --symlink-dconf >/dev/null
  if (( APPLY )); then
    local f
    for f in system-auth password-auth; do
      write_file "$PROFILE_DIR/$f" "$(with_block "$PROFILE_DIR/$f")"
    done
    # hosts-Zeile ohne nss-resolve (Vorlage mit {if …}-Bedingungen, nur „resolve [ … ]“ entfernen)
    write_file "$PROFILE_DIR/nsswitch.conf" "$(sed -E '/^hosts:/ s/[[:space:]]*resolve([[:space:]]+\[[^]]*\])?//' \
      "$PROFILE_DIR/nsswitch.conf")"
  else
    echo "[dry-run] kidctl-Block in $PROFILE_DIR/system-auth und password-auth einfügen, „resolve“ aus nsswitch.conf"
  fi
  # shellcheck disable=SC2086  # Funktionen sind einzelne Wörter
  run authselect select custom/kidctl $features
}

authselect_remove() {
  local current; current="$(authselect current --raw 2>/dev/null || true)"
  if [[ "${current%% *}" == custom/kidctl ]]; then
    local prev; prev="$(cat "$PREV" 2>/dev/null || echo local)"
    # shellcheck disable=SC2086
    run authselect select $prev
  fi
  run rm -rf "$PROFILE_DIR"
  run rm -f "$PREV"
}

# ---------- openSUSE: Hülle um common-account-pc ----------

suse_install() {
  [[ -f "$PAMD/$SUSE_PC" ]] || die "$PAMD/$SUSE_PC fehlt (pam-config --create?)"
  local wrapper="#%PAM-1.0
# kidctl: Hülle um die von pam-config verwaltete Datei $SUSE_PC (Änderungen per pam-config wirken weiter).
# Entfernen von kidctl stellt den Verweis common-account -> $SUSE_PC wieder her.
$BLOCK
account    include                     $SUSE_PC"
  local target="$PAMD/common-account"
  # Verweis (Normalfall) oder schon unsere Hülle -> Hülle schreiben (mv ersetzt den Verweis selbst)
  if [[ -L "$target" || ! -e "$target" ]] || grep -q "include[[:space:]]\+$SUSE_PC" "$target"; then
    write_file "$target" "$wrapper"
  else
    # Selbst verwaltete Datei (ohne pam-config): Block direkt einfügen
    write_file "$target" "$(with_block "$target")"
  fi
}

suse_remove() {
  local target="$PAMD/common-account"
  [[ -f "$target" && ! -L "$target" ]] && grep -qxF "$BEGIN" "$target" || return 0
  if grep -q "include[[:space:]]\+$SUSE_PC" "$target"; then
    run ln -sfn "$SUSE_PC" "$target"
  else
    write_file "$target" "$(strip_block "$target")"
  fi
}

# ---------- Fedora ohne authselect ----------

plain_files() { echo "$PAMD/system-auth" "$PAMD/password-auth"; }

case "$CMD" in
  status)
    for f in "$PAMD/system-auth" "$PAMD/password-auth" "$PAMD/common-account"; do
      [[ -e "$f" ]] || continue
      if grep -qxF "$BEGIN" "$f"; then echo "kidctl-Block vorhanden in $f"; else echo "kein kidctl-Block in $f"; fi
    done ;;
  install|remove)
    (( APPLY )) && [[ $EUID -ne 0 && -z "$ROOT" ]] && die "als root ausführen"
    fam="$(family)"
    case "$fam/$CMD" in
      authselect/install) authselect_install ;;
      authselect/remove) authselect_remove ;;
      suse/install) suse_install ;;
      suse/remove) suse_remove ;;
      fedora-plain/install) for f in $(plain_files); do write_file "$f" "$(with_block "$f")"; done ;;
      fedora-plain/remove) for f in $(plain_files); do write_file "$f" "$(strip_block "$f")"; done ;;
    esac
    # Nach „remove“ kann ein Profil custom/kidctl übrig sein, falls authselect nicht mehr verwaltet
    [[ "$fam" != authselect && "$CMD" == remove && -d "$PROFILE_DIR" ]] && run rm -rf "$PROFILE_DIR"
    (( APPLY )) || echo "[dry-run] mit --apply ausführen."
    true ;;
  *) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
