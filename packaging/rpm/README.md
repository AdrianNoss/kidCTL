# RPM-Pakete für Fedora und openSUSE (Client)

Gleicher Code wie das Arch- und Debian-Paket, `noarch`. Unterstützt: Fedora 44/45 (KDE-Edition, Workstation),
openSUSE Tumbleweed und Leap 16, amd64. Alle Abhängigkeiten kommen aus den offiziellen Repositories (Leap 16:
`dbus_fast` statt `dbus-next`, Import-Rückfall in `agent/kidctl_agent/logind.py`).

| Paket | Inhalt |
|---|---|
| `kidctl` | Agent, Tray-App, `kidctl`-Befehl, systemd-Units, PAM-Skript (`kidctl-pam.sh`), Browser-Policies, Basislisten (`base-programs-fedora.txt`, `-suse.txt`, `%post` setzt den Verweis `base-programs.txt`) |
| `kidctl-selinux` | Policy-Modul `kidctl.pp` (Priorität 200), kommt automatisch mit, wenn `selinux-policy-targeted` installiert ist |
| `kidctl-plasma` | SDDM-Theme mit dem Hinweis der Login-Sperre (nur mit SDDM; Fedora KDE nutzt den Plasma Login Manager) |
| `kidctl-gnome` | AppIndicator-Voreinstellung (Schema-Override), Eintrag „KidCTL“ |

## Bauen und testen

```bash
packaging/rpm/build-rpm.py /tmp/rpms --container             # Fedora-Container (podman), sonst rpmbuild nötig
packaging/rpm/rpm-repo.py /tmp/rpms /tmp/repo/rpm --key <FPR>  # signiertes Repo (GNUPGHOME!, rpm-tools, createrepo_c)
```

Im Normalfall erledigt das `packaging/repo/kidctl-repo-build.sh` mit (Ergebnis unter `repo/rpm`). In CI baut der
Job `rpm` in `release.yml`/`prerelease.yml`. Version aus `packaging/arch/PKGBUILD` (`0.52.0dev3` → `0.52.0~dev3`).

## Login-Sperre (`kidctl-pam-rpm.sh`, installiert als `/usr/lib/kidctl/kidctl-pam.sh`)

- **Fedora:** authselect-Profil `custom/kidctl` auf Basis des bisherigen Profils (in `/var/lib/kidctl/authselect.prev`
  gemerkt), kidctl-Block vor den account-Zeilen von `system-auth`/`password-auth`, `hosts:` ohne `resolve`
  (authselect verwaltet `/etc/nsswitch.conf`). `%triggerin -- authselect-libs` erneuert das Profil nach Updates.
- **openSUSE:** `pam-config` kennt `pam_listfile`/`pam_echo` nicht. `/etc/pam.d/common-account` wird eine Hülle
  (Block + `include common-account-pc`), beim Entfernen wieder der Verweis. `nsswitch`: Kopie aus `/usr/etc`, nur
  wenn dort `resolve` steht.

## SELinux

Enforcing bleibt an. `selinux/kidctl.te` ist von Hand aus `audit2allow`-Meldungen der Test-VMs gekürzt:
`kidctl_run_t` für `/run/kidctl` (für alle Domänen lesbar: PAM unter `xdm_t`, `sshd_session_t`, `local_login_t`),
`/run/kidctl-dns` als `named_var_run_t`, `nnp_transition` init → `named_t` (Fedora startet unbound mit
`NoNewPrivileges`), Bind an Ports ab 5300. Gebaut im Modulformat 19 (`checkmodule -c 19`), weil libsepol in Leap 16 nur
bis 22 liest. Prüfen in der VM: `ausearch -m avc -ts recent`.

## Test-VMs

`KIDCTL_VM_DISTRO=fedora-kde|fedora-ws|tumbleweed|leap16 dev/vm/vm.sh create --apply` (siehe `dev/vm/README.md`).
Fedora installiert unsignierte Pakete nur mit `rpm -U --nosignature` oder aus einem Repo mit `gpgcheck=0` (nur Test).
