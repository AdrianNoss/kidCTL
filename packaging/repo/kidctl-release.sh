#!/usr/bin/env bash
# Release abschließen: auf den Bau in GitHub Actions warten, Pakete holen, lokal signieren, veröffentlichen.
#
#   kidctl-release.sh [--apply] [LAUF-ID]
#
# Vorher: Version in agent/kidctl_agent/__init__.py und packaging/arch/PKGBUILD erhöhen, committen, auf main
# pushen – der Workflow release.yml legt dann das Tag v<Version> an und baut. Dieses Skript
#   1. sucht den Lauf zum Commit des Tags (wartet, bis es ihn gibt und er fertig ist),
#   2. kidctl-repo-build.sh --ci   Linux-Pakete holen, GPG-signieren, pacman-/APT-Repo aktualisieren,
#   3. build.py fetch + sign       Windows-Installer holen, latest.json mit dem Update-Schlüssel signieren,
#   4. kidctl-repo-publish.sh      auf den Server (Ziel: KIDCTL_REPO_TARGET oder $REPO_HOME/publish-target),
#   5. Repo-Archiv kidctl-repo-<Version>.tar.zst (+ .sha256) aus $REPO_DIR für das Server-Image (image.yml),
#   6. gh release create v<Version> GitHub-Release mit Installer, Repo-Archiv, SHA-256, Link zum Lauf und Kurztext.
# Kurztext: --notes DATEI (Markdown, Englisch), sonst packaging/repo/notes/v<Version>.md, sonst der Abschnitt
# „## <Version> – <Datum>“ aus CHANGELOG.md (Englisch; fehlt er, bricht --apply ab). Der Text verlinkt den ganzen
# Changelog auf der Projektseite und CHANGELOG.de.md. Gibt es das Release schon, ergänzt Schritt 6 nur fehlende Assets.
# Ohne --apply: nur anzeigen (die Schritte 2–6 laufen als Dry-Run). Braucht die gh CLI (angemeldet).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/common.sh"
ROOT="$(cd "$HERE/../.." && pwd)"
GITHUB_REPO=AdrianNoss/kidCTL
RUN=""
NOTES=""
args=("$@")
for i in "${!args[@]}"; do
  a="${args[$i]}"
  [[ "$a" =~ ^[0-9]+$ ]] && RUN="$a"
  [[ "$a" == "--notes" ]] && NOTES="${args[$((i + 1))]:-}"
  [[ "$a" == --notes=* ]] && NOTES="${a#--notes=}"
done
[[ -z "$NOTES" || -f "$NOTES" ]] || die "Notizdatei $NOTES fehlt"
apply=(); (( APPLY )) && apply=(--apply)

ver="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/agent/kidctl_agent/__init__.py")"
[[ -n "$ver" ]] || die "Version in agent/kidctl_agent/__init__.py nicht gefunden"
echo "==> Release $ver"

if [[ -z "$RUN" ]]; then
  # Tag und Lauf erscheinen erst nach dem Push – bis zu 10 Minuten warten
  for i in $(seq 1 40); do
    sha="$(gh api "repos/$GITHUB_REPO/commits/v$ver" --jq .sha 2>/dev/null || true)"
    if [[ -n "$sha" ]]; then
      RUN="$(gh run list -R "$GITHUB_REPO" -w release.yml -c "$sha" -L 1 --json databaseId -q '.[0].databaseId' || true)"
      [[ -n "$RUN" ]] && break
    fi
    if (( ! APPLY )); then
      [[ -n "$sha" ]] && die "Tag v$ver vorhanden, aber kein Lauf von release.yml zu ${sha:0:7} – LAUF-ID angeben?"
      die "Tag v$ver fehlt – Version erhöht und auf main gepusht?"
    fi
    (( i == 1 )) && echo "Warte auf Tag v$ver und den Lauf in GitHub Actions …"
    sleep 15
  done
  [[ -n "$RUN" ]] || die "nach 10 Minuten kein Lauf zu v$ver – Version erhöht und auf main gepusht?"
fi
echo "==> Lauf $RUN: https://github.com/$GITHUB_REPO/actions/runs/$RUN"
if (( APPLY )); then
  gh run watch "$RUN" -R "$GITHUB_REPO" --exit-status --interval 30 > /dev/null || die "Lauf $RUN fehlgeschlagen"
else
  echo "[dry-run] gh run watch $RUN (Status: $(gh run view "$RUN" -R "$GITHUB_REPO" --json status,conclusion -q '.status + " " + .conclusion'))"
fi

echo "==> Linux-Pakete"
"$HERE/kidctl-repo-build.sh" "${apply[@]}" --ci "$RUN"
echo "==> Windows-Installer"
python3 "$ROOT/packaging/windows/build.py" fetch "${apply[@]}" --run "$RUN"
python3 "$ROOT/packaging/windows/build.py" sign "${apply[@]}"
echo "==> Veröffentlichen"
"$HERE/kidctl-repo-publish.sh" "${apply[@]}"

exe="KidCTL-Setup-$ver.exe"
exe_path="$REPO_DIR/windows/$exe"

echo "==> Repo-Archiv für das Server-Image"
# Inhalt von $REPO_DIR (Pacman, deb/, rpm/, windows/ mit latest.json + Signatur, kidctl-repo.asc) als Release-Asset;
# der Image-Workflow (image.yml) prüft die Signaturen und legt es nach /srv/repo. Liegt außerhalb von $REPO_DIR,
# damit es nicht mit auf den Server geht.
ASSET_DIR="$REPO_HOME/release-assets"
archive="kidctl-repo-$ver.tar.zst"
archive_path="$ASSET_DIR/$archive"
# darüber nur die aktuelle Version aufnehmen (KIDCTL_ARCHIVE_MAX_MB nur für Tests)
ARCHIVE_MAX=$(( ${KIDCTL_ARCHIVE_MAX_MB:-300} * 1024 * 1024 ))
# Dateien, die nicht zur Version $ver gehören (ältere Installer, die build.py sign als Rückfall liegen lässt, und
# Pakete, die repo-add nicht entfernt hat). Kein Index zeigt auf sie: latest.json nennt nur den neuesten Installer,
# kidctl.db, APT und repodata nur die aktuellen Pakete.
outdated() {
  (cd "$REPO_DIR" && find . -type f \( -name 'KidCTL-Setup-*.exe' -o -name '*.pkg.tar.zst' -o -name '*.pkg.tar.zst.sig' \
    -o -name '*.deb' -o -name '*.rpm' \) ! -name "*[-_]${ver}[-.]*" | sort)
}
make_archive() {   # make_archive [Ausschlussliste]
  local ex=(); [[ -n "${1:-}" ]] && ex=(--exclude-from="$1")
  # feste Reihenfolge, Besitzer 0:0 (keine lokalen Benutzernamen im Archiv)
  tar --zstd --sort=name --owner=0 --group=0 --numeric-owner "${ex[@]}" -C "$REPO_DIR" -cf "$archive_path.tmp" .
  mv "$archive_path.tmp" "$archive_path"
}
if (( APPLY )); then
  ls "$REPO_DIR"/kidctl-"$ver"-*-any.pkg.tar.zst > /dev/null 2>&1 \
    || die "$REPO_DIR enthält kein kidctl $ver – Schritt „Linux-Pakete“ fehlgeschlagen?"
  for f in "$REPO_NAME.db.tar.zst" "$PUBKEY_NAME" deb/dists/stable/InRelease rpm/repodata/repomd.xml.asc \
           windows/latest.json windows/latest.json.sig "windows/$exe"; do
    [[ -f "$REPO_DIR/$f" ]] || die "$REPO_DIR/$f fehlt – Repo unvollständig, kein Archiv"
  done
  mkdir -p "$ASSET_DIR"
  make_archive
  size="$(stat -c %s "$archive_path")"
  if (( size >= ARCHIVE_MAX )); then
    list="$(mktemp)"; outdated > "$list"
    echo "Archiv $((size / 1024 / 1024)) MB ≥ $((ARCHIVE_MAX / 1024 / 1024)) MB – nur Version $ver, ohne $(wc -l < "$list") ältere Datei(en)"
    make_archive "$list"; rm -f "$list"
    size="$(stat -c %s "$archive_path")"
  fi
  (cd "$ASSET_DIR" && sha256sum "$archive" > "$archive.sha256")
  echo "$archive_path ($((size / 1024 / 1024)) MB), SHA-256 $(cut -d' ' -f1 "$archive_path.sha256")"
else
  est="noch kein Repo"; [[ -d "$REPO_DIR" ]] && est="Repo jetzt $(du -sh "$REPO_DIR" | cut -f1)"
  echo "[dry-run] tar --zstd -C $REPO_DIR -cf $archive_path . ($est; ab 300 MB nur Version $ver)"
  echo "[dry-run] sha256sum $archive > $archive_path.sha256"
fi

echo "==> GitHub-Release v$ver"
if [[ -f "$exe_path" ]]; then
  digest="$(sha256sum "$exe_path" | cut -d' ' -f1)"
elif (( APPLY )); then
  die "$exe_path fehlt – Schritt „Windows-Installer“ fehlgeschlagen?"
else
  digest="<SHA-256 nach dem Holen>"
fi
[[ -z "$NOTES" && -f "$HERE/notes/v$ver.md" ]] && NOTES="$HERE/notes/v$ver.md"
if [[ -n "$NOTES" ]]; then
  highlights="$(cat "$NOTES")"
else
  # Abschnitt der Version aus dem englischen Changelog; ### Features/Fixes werden zu Unterüberschriften der Highlights
  highlights="$(awk -v v="$ver" '/^## / { on = ($2 == v); next } on' "$ROOT/CHANGELOG.md" \
    | sed -E 's/^### /#### /' | sed -e '/./,$!d' | sed -e ':a' -e '/^\n*$/{$d;N;ba' -e '}')"
  if [[ -z "$highlights" ]]; then
    msg="CHANGELOG.md hat keinen Abschnitt „## $ver – <Datum>“ – „Unreleased“ beim Übergang nach main in die Version umbenannt?"
    (( APPLY )) && die "$msg"
    echo "[dry-run] Warnung: $msg"
  fi
fi
blob="https://github.com/$GITHUB_REPO/blob/main"
wiki="https://kidctl.de/docs"
body="$(cat <<EOT
KidCTL is self-hosted parental control for **Windows 10/11** and **Linux** (Arch, Debian, Ubuntu, Fedora, openSUSE with KDE Plasma or GNOME on Wayland). A server you run yourself gives parents a web interface to manage screen time, game time, allowed apps and websites; an agent on each child's computer enforces the rules, also offline. No cloud, no telemetry.

### Downloads

- **Windows:** \`$exe\` below – run as administrator on the child's computer and enter your server address and the pairing code from the web interface (Devices → Pair). This build is **not code-signed yet**, so Windows SmartScreen asks for confirmation.
- **Linux:** packages from your server's package repository (\`pacman -S kidctl\` / \`apt install kidctl\` / \`dnf install kidctl\` / \`zypper install kidctl\`), see [Linux guide]($wiki/child-linux/).
- **Server:** Docker Compose, see [server guide]($wiki/server/) and [installation overview]($wiki/installation/).

SHA-256 \`$exe\`: \`$digest\`
Built by GitHub Actions from this tag ([run](https://github.com/$GITHUB_REPO/actions/runs/$RUN)).

### Highlights of this version

${highlights:-–}

[Full changelog](https://kidctl.de/changelog/) · [Changelog (German)]($blob/CHANGELOG.de.md) · [Code signing policy]($wiki/code-signing/) · [Privacy]($wiki/code-signing/#privacy)
EOT
)"
assets=("$exe_path" "$archive_path" "$archive_path.sha256")
exists=0
gh release view "v$ver" -R "$GITHUB_REPO" > /dev/null 2>&1 && exists=1
if (( exists )); then
  # Bestehendes Release: Text bleibt, nur fehlende Assets ergänzen (z. B. das Repo-Archiv für ein Image, das
  # nachträglich gebaut wird). Vorhandene Assets werden nie ersetzt.
  have="$(gh release view "v$ver" -R "$GITHUB_REPO" --json assets -q '.assets[].name')"
  missing=()
  for a in "${assets[@]}"; do grep -qxF "$(basename "$a")" <<< "$have" || missing+=("$a"); done
  if (( ${#missing[@]} == 0 )); then
    echo "GitHub-Release v$ver gibt es schon, alle Assets vorhanden – übersprungen."
  else
    echo "GitHub-Release v$ver gibt es schon – ergänze: $(for a in "${missing[@]}"; do printf '%s ' "$(basename "$a")"; done)"
    run gh release upload "v$ver" "${missing[@]}" -R "$GITHUB_REPO"
  fi
elif (( APPLY )); then
  printf '%s\n' "$body" | gh release create "v$ver" "${assets[@]}" -R "$GITHUB_REPO" --verify-tag \
    --title "KidCTL $ver" --notes-file -
else
  echo "[dry-run] gh release create v$ver ${assets[*]} -R $GITHUB_REPO --verify-tag --title \"KidCTL $ver\" --notes-file - <<"
  printf '%s\n' "$body" | sed 's/^/    | /'
fi
echo "==> Release $ver fertig."
