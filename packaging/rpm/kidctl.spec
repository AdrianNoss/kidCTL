# kidCTL für Fedora und openSUSE (Tumbleweed, Leap 16). Gebaut von packaging/rpm/build-rpm.py:
#   rpmbuild -bb --define "kidctl_version 0.52.0" --define "kidctl_release 1" kidctl.spec
# Quelle ist ein Auszug des Repos (build-rpm.py packt ihn). Ein Satz Pakete (noarch) für beide Familien;
# Unterschiede (PAM per authselect bzw. pam-config, Basisliste) klären die Scriptlets zur Laufzeit.

%global kidctl_lib /usr/lib/kidctl
%global debug_package %{nil}
# Python-Dateien nicht beim Bau vorkompilieren (Agent startet mit PYTHONDONTWRITEBYTECODE)
%global __brp_python_bytecompile %{nil}
%global __os_install_post %{nil}

Name:           kidctl
Version:        %{kidctl_version}
Release:        %{kidctl_release}
Summary:        Parental Control – Agent (Bildschirmzeit, Login-Sperre) und Tray-App
License:        AGPL-3.0-or-later
URL:            https://github.com/AdrianNoss/kidCTL
Source0:        kidctl-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  selinux-policy-devel

Requires:       python3 >= 3.12
Requires:       python3-pydantic >= 2
Requires:       python3-websockets >= 13
Requires:       python3-pyside6
# Fedora: python3-dbus-next, openSUSE Tumbleweed: python3-dbus_next, Leap 16: nur der API-gleiche Fork dbus_fast
Requires:       (python3-dbus-next or python3-dbus_next or python3-dbus_fast)
Requires:       libnotify
Requires:       util-linux
Requires:       systemd
Requires:       pam
Requires:       unbound
Requires:       nftables
Requires:       acl
Requires:       polkit
# Fedora: authselect verwaltet PAM; openSUSE: pam-config
Requires:       (authselect or pam-config)
# SELinux bleibt Enforcing: Policy-Modul automatisch, wenn das System eine SELinux-Policy hat
Requires:       (kidctl-selinux = %{version}-%{release} if selinux-policy-targeted)
# Paketnamen der Desktops unterscheiden sich (plasma-workspace / plasma6-workspace) – Programmdateien nicht
Recommends:     (kidctl-plasma if /usr/bin/plasmashell)
Recommends:     (kidctl-gnome if /usr/bin/gnome-shell)
Requires(post): systemd
Requires(preun): systemd

%description
Root-Agent und Tray-App von kidCTL: Bildschirmzeit, Zeitfenster, Login-Sperre, Programm- und Website-Filter,
USB-Sperre. Desktop-Anpassungen in kidctl-plasma bzw. kidctl-gnome.

%package selinux
Summary:        Parental Control – SELinux-Policy-Modul
Requires:       selinux-policy-targeted
Requires(post): policycoreutils
Requires(postun): policycoreutils

%description selinux
Minimales SELinux-Modul für kidCTL (Dateikontexte, Login-Sperre unter xdm_t, DNS-Filter mit unbound,
USB-Prüfung aus polkit). SELinux bleibt im Modus Enforcing.

%package plasma
Summary:        Parental Control – Anpassungen für KDE Plasma (SDDM-Theme mit Hinweis der Login-Sperre)
Requires:       kidctl = %{version}-%{release}
# Kein „Requires: sddm“: Fedora 44+ (KDE-Edition) nutzt Plasma Login Manager – das SDDM-Theme wirkt nur mit SDDM
Requires:       /usr/bin/plasmashell

%description plasma
SDDM-Theme (Breeze-Hülle) mit den Hinweisen der kidCTL-Login-Sperre.

%package gnome
Summary:        Parental Control – Anpassungen für GNOME (Tray-Symbol per AppIndicator, Eintrag „KidCTL“)
Requires:       kidctl = %{version}-%{release}
Requires:       /usr/bin/gnome-shell
# openSUSE hat die Erweiterung nicht in den offiziellen Repos (dort kein Tray-Symbol, siehe docs/limitations)
Recommends:     gnome-shell-extension-appindicator

%description gnome
AppIndicator-Erweiterung als Voreinstellung für alle User und Eintrag „KidCTL“ in der Anwendungsübersicht.

%prep
%setup -q

%build
# Modulformat 19 statt des aktuellen (Fedora 45: 24): libsepol in openSUSE Leap 16 liest nur bis 22. -M wie im
# Makefile bei MCS (wird durch die Überschreibung von CHECKMODULE sonst nicht ergänzt).
make -f /usr/share/selinux/devel/Makefile -C packaging/rpm/selinux CHECKMODULE="checkmodule -M -c 19" kidctl.pp

%install
lib=%{buildroot}%{kidctl_lib}
install -d "$lib"
cp -r agent/kidctl_agent common/kidctl_common tray/kidctl_tray "$lib/"
find "$lib" \( -name __pycache__ -o -name tests \) -prune -exec rm -rf {} +
chmod -R u=rwX,go=rX "$lib"
install -m644 packaging/arch/kidctl-main.py packaging/arch/kidctl-tray-main.py "$lib/"
install -m755 packaging/rpm/kidctl-pam-rpm.sh "$lib/kidctl-pam.sh"
install -m755 packaging/mounts/kidctl-noexec.sh packaging/dns/kidctl-nsswitch.sh packaging/usb/kidctl-media-check "$lib/"
install -m644 packaging/rpm/base-programs-fedora.txt packaging/rpm/base-programs-suse.txt "$lib/"
touch "$lib/base-programs.txt"

install -Dm755 packaging/arch/kidctl %{buildroot}%{_bindir}/kidctl
install -Dm755 packaging/arch/kidctl-tray %{buildroot}%{_bindir}/kidctl-tray
install -Dm644 packaging/arch/kidctl-agent.service %{buildroot}%{_unitdir}/kidctl-agent.service
install -Dm644 packaging/mounts/kidctl-noexec.service %{buildroot}%{_unitdir}/kidctl-noexec.service
sed 's|/usr/bin/unbound|/usr/sbin/unbound|' packaging/dns/kidctl-dns@.service > kidctl-dns@.service
install -Dm644 kidctl-dns@.service %{buildroot}%{_unitdir}/kidctl-dns@.service
install -Dm644 packaging/usb/49-kidctl-media.rules %{buildroot}%{_datadir}/polkit-1/rules.d/49-kidctl-media.rules
install -Dm644 packaging/dns/firefox-policies.json %{buildroot}%{_sysconfdir}/firefox/policies/policies.json
install -Dm644 packaging/dns/chromium-policies.json %{buildroot}%{_sysconfdir}/chromium/policies/managed/kidctl.json
install -Dm644 packaging/dns/chromium-policies.json %{buildroot}%{_sysconfdir}/opt/chrome/policies/managed/kidctl.json
install -Dm644 packaging/arch/kidctl-tray.desktop %{buildroot}%{_datadir}/applications/kidctl-tray.desktop
install -Dm644 packaging/arch/kidctl-tray.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/kidctl-tray.desktop
install -Dm644 packaging/arch/kidctl.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/kidctl.svg
install -Dm644 LICENSE %{buildroot}%{_datadir}/licenses/kidctl/LICENSE

install -Dm644 packaging/rpm/selinux/kidctl.pp %{buildroot}%{_datadir}/selinux/packages/kidctl.pp

install -Dm644 /dev/null %{buildroot}%{_datadir}/kidctl/desktop/plasma
install -Dm644 -t %{buildroot}%{_datadir}/sddm/themes/kidctl packaging/sddm/theme/Main.qml packaging/sddm/theme/metadata.desktop
ln -s ../breeze/theme.conf %{buildroot}%{_datadir}/sddm/themes/kidctl/theme.conf
install -Dm644 packaging/sddm/zz-kidctl-theme.conf %{buildroot}%{_sysconfdir}/sddm.conf.d/zz-kidctl-theme.conf

install -Dm644 /dev/null %{buildroot}%{_datadir}/kidctl/desktop/gnome
install -Dm644 packaging/gnome/90_kidctl.gschema.override %{buildroot}%{_datadir}/glib-2.0/schemas/90_kidctl.gschema.override
install -Dm644 packaging/gnome/kidctl.desktop %{buildroot}%{_datadir}/applications/kidctl.desktop

# ---------- kidctl ----------

%post
# Basisliste der Familie (Fedora bzw. openSUSE)
. /etc/os-release 2>/dev/null || true
case " ${ID:-} ${ID_LIKE:-} " in
  *suse*) ln -sfn base-programs-suse.txt %{kidctl_lib}/base-programs.txt ;;
  *) ln -sfn base-programs-fedora.txt %{kidctl_lib}/base-programs.txt ;;
esac
%{kidctl_lib}/kidctl-pam.sh install --apply >/dev/null || echo "==> WARNUNG: Login-Sperre nicht eingetragen ($0) – %{kidctl_lib}/kidctl-pam.sh install --apply"
%{kidctl_lib}/kidctl-nsswitch.sh install --apply >/dev/null || true
systemctl daemon-reload >/dev/null 2>&1 || true
if [ "$1" -eq 1 ]; then
  cat <<'MSG'
==> kidctl installiert. Login-Sperre eingetragen (Fedora: authselect-Profil custom/kidctl, openSUSE: common-account).
==> Je Desktop zusätzlich: kidctl-plasma (KDE Plasma) bzw. kidctl-gnome (GNOME).
==> Gerät koppeln und Agent starten:
      sudo kidctl enroll https://app.kidctl.de <KOPPLUNGSCODE>
      sudo systemctl enable --now kidctl-agent.service
MSG
else
  systemctl try-restart kidctl-agent.service >/dev/null 2>&1 || true
fi
if [ -x /usr/bin/plasmashell ] && [ ! -e %{_datadir}/kidctl/desktop/plasma ]; then
  echo "==> KDE Plasma gefunden: bitte zusätzlich das Paket kidctl-plasma installieren"
fi
if [ -x /usr/bin/gnome-shell ] && [ ! -e %{_datadir}/kidctl/desktop/gnome ]; then
  echo "==> GNOME gefunden: bitte zusätzlich das Paket kidctl-gnome installieren"
fi

# authselect-Update: Profil custom/kidctl aus dem (neuen) Basisprofil neu erzeugen
%triggerin -- authselect-libs
if [ -d /etc/authselect/custom/kidctl ]; then
  %{kidctl_lib}/kidctl-pam.sh install --apply >/dev/null || true
fi

%preun
if [ "$1" -eq 0 ]; then
  systemctl disable --now kidctl-agent.service >/dev/null 2>&1 || true
  systemctl stop kidctl-noexec.service >/dev/null 2>&1 || true   # nimmt noexec zurück
  # noexec-Homes und -Spieleordner (transiente Mounts des Agenten) aushängen
  for u in $(systemctl list-units --type=mount --all --plain --no-legend 2>/dev/null | awk '{print $1}'); do
    case "$(systemctl show "$u" -p Description --value)" in
      # belegt (Kind angemeldet) -> lazy aushängen, sonst bliebe noexec bis zum Neustart
      "kidctl: noexec-Home"|"kidctl: noexec-Spieleordner")
        systemctl stop "$u" >/dev/null 2>&1 || umount -l "$(systemctl show "$u" -p Where --value)" 2>/dev/null || true ;;
    esac
  done
  %{kidctl_lib}/kidctl-pam.sh remove --apply >/dev/null || true
  %{kidctl_lib}/kidctl-nsswitch.sh remove --apply >/dev/null || true
  systemctl stop 'kidctl-dns@*.service' >/dev/null 2>&1 || true
  nft delete table inet kidctl_dns 2>/dev/null || true
  rm -rf /run/kidctl
fi

%postun
systemctl daemon-reload >/dev/null 2>&1 || true
if [ "$1" -eq 0 ]; then
  systemctl reset-failed 'kidctl*' >/dev/null 2>&1 || true
  # zur Laufzeit erzeugter Python-Bytecode gehört keinem Paket
  find %{kidctl_lib} -depth -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
  find %{kidctl_lib} -depth -type d -empty -delete 2>/dev/null || true
  echo "==> Zustand (Geräte-Token, Policy, Nutzung) bleibt in /var/lib/kidctl – bei Bedarf löschen."
fi

# ---------- kidctl-selinux ----------

%post selinux
semodule -n -X 200 -i %{_datadir}/selinux/packages/kidctl.pp
if selinuxenabled 2>/dev/null; then
  load_policy || true
  restorecon -R %{kidctl_lib} /run/kidctl /var/lib/kidctl %{_bindir}/kidctl %{_bindir}/kidctl-tray 2>/dev/null || true
fi

%postun selinux
if [ "$1" -eq 0 ]; then
  semodule -n -X 200 -r kidctl >/dev/null 2>&1 || true
  if selinuxenabled 2>/dev/null; then
    load_policy || true
    restorecon -R %{kidctl_lib} /run/kidctl /var/lib/kidctl 2>/dev/null || true
  fi
fi

# ---------- kidctl-gnome ----------

%post gnome
glib-compile-schemas %{_datadir}/glib-2.0/schemas >/dev/null 2>&1 || true

%postun gnome
glib-compile-schemas %{_datadir}/glib-2.0/schemas >/dev/null 2>&1 || true

%files
%license %{_datadir}/licenses/kidctl/LICENSE
%dir %{kidctl_lib}
%{kidctl_lib}/kidctl_agent/
%{kidctl_lib}/kidctl_common/
%{kidctl_lib}/kidctl_tray/
%{kidctl_lib}/kidctl-main.py
%{kidctl_lib}/kidctl-tray-main.py
%{kidctl_lib}/kidctl-pam.sh
%{kidctl_lib}/kidctl-noexec.sh
%{kidctl_lib}/kidctl-nsswitch.sh
%{kidctl_lib}/kidctl-media-check
%{kidctl_lib}/base-programs-fedora.txt
%{kidctl_lib}/base-programs-suse.txt
%ghost %{kidctl_lib}/base-programs.txt
%{_bindir}/kidctl
%{_bindir}/kidctl-tray
%{_unitdir}/kidctl-agent.service
%{_unitdir}/kidctl-noexec.service
%{_unitdir}/kidctl-dns@.service
%dir %{_datadir}/polkit-1
%dir %{_datadir}/polkit-1/rules.d
%{_datadir}/polkit-1/rules.d/49-kidctl-media.rules
%dir %{_sysconfdir}/firefox
%dir %{_sysconfdir}/firefox/policies
%config(noreplace) %{_sysconfdir}/firefox/policies/policies.json
%dir %{_sysconfdir}/chromium
%dir %{_sysconfdir}/chromium/policies
%dir %{_sysconfdir}/chromium/policies/managed
%config(noreplace) %{_sysconfdir}/chromium/policies/managed/kidctl.json
%dir %{_sysconfdir}/opt/chrome
%dir %{_sysconfdir}/opt/chrome/policies
%dir %{_sysconfdir}/opt/chrome/policies/managed
%config(noreplace) %{_sysconfdir}/opt/chrome/policies/managed/kidctl.json
%{_datadir}/applications/kidctl-tray.desktop
%config(noreplace) %{_sysconfdir}/xdg/autostart/kidctl-tray.desktop
%{_datadir}/icons/hicolor/scalable/apps/kidctl.svg
%dir %{_datadir}/kidctl
%dir %{_datadir}/kidctl/desktop

%files selinux
%{_datadir}/selinux/packages/kidctl.pp

%files plasma
%{_datadir}/kidctl/desktop/plasma
%{_datadir}/sddm/themes/kidctl/
%config(noreplace) %{_sysconfdir}/sddm.conf.d/zz-kidctl-theme.conf

%files gnome
%{_datadir}/kidctl/desktop/gnome
%{_datadir}/glib-2.0/schemas/90_kidctl.gschema.override
%{_datadir}/applications/kidctl.desktop
