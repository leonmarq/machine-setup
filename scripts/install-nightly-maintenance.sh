#!/usr/bin/env bash
set -euo pipefail
if (( EUID != 0 )); then
    printf 'Bitte mit sudo ausfuehren.\n' >&2
    exit 1
fi
account=${1:-${SUDO_USER:-}}
if [[ -z "$account" || "$account" == root ]]; then
    printf 'Aufruf: sudo bash scripts/install-nightly-maintenance.sh "$USER"\n' >&2
    exit 1
fi
entry=$(getent passwd "$account") || { printf 'Unbekannter Benutzer: %s\n' "$account" >&2; exit 1; }
IFS=: read -r account _ account_uid _ _ account_home _ <<< "$entry"
if (( account_uid == 0 )) || [[ ! -d "$account_home" ]]; then
    printf 'Ein normaler Benutzer mit vorhandenem Home-Verzeichnis ist erforderlich.\n' >&2
    exit 1
fi
readonly repo_dir=$(cd -- "$(dirname -- "$0")/.." && pwd)
readonly source_dir="$repo_dir/config/nightly-maintenance"
readonly destination=/usr/local/lib/nightly-maintenance
for command in apt-get snap flatpak python3 zenity; do
    command -v "$command" >/dev/null || { printf 'Fehlendes Programm: %s\n' "$command" >&2; exit 1; }
done
/usr/bin/python3 -c 'from gi.repository import Gio, GLib'
for script in nightly-maintenance.sh user-updates.sh; do
    /bin/bash -n "$source_dir/$script"
done
printf -v quoted_account '%q' "$account"
printf -v quoted_home '%q' "$account_home"
printf -v quoted_inventory '%q' "$repo_dir/packages"
contents=$(< "$source_dir/nightly-maintenance.sh")
contents=${contents/'readonly ACCOUNT=leonmarq'/"readonly ACCOUNT=$quoted_account"}
contents=${contents/'readonly ACCOUNT_HOME=/home/leonmarq'/"readonly ACCOUNT_HOME=$quoted_home"}
contents=${contents/'readonly INVENTORY_DIR=/home/leonmarq/Code/machine-setup/packages'/"readonly INVENTORY_DIR=$quoted_inventory"}
staged_script=$(mktemp)
staged_warning=$(mktemp)
trap 'rm -f -- "$staged_script" "$staged_warning"' EXIT
printf '%s\n' "$contents" > "$staged_script"
/bin/bash -n "$staged_script"
install -d -o root -g root -m 0755 "$destination"
install -o root -g root -m 0755 "$staged_script" "$destination/nightly-maintenance.sh"
install -o root -g root -m 0755 "$source_dir/user-updates.sh" "$destination/user-updates.sh"
install -o root -g root -m 0644 "$repo_dir/scripts/sync-package-inventory.py" "$destination/sync-package-inventory.py"
install -o root -g root -m 0644 "$source_dir/maintenance.py" "$destination/maintenance.py"
warning=$(< "$source_dir/nightly-maintenance-warning.service")
warning=${warning/'User=leonmarq'/"User=$account"}
warning=${warning/'Environment=HOME=/home/leonmarq'/"Environment=\"HOME=$account_home\""}
warning=${warning//\/run\/user\/1000/\/run\/user\/$account_uid}
printf '%s\n' "$warning" > "$staged_warning"
install -o root -g root -m 0644 "$staged_warning" /etc/systemd/system/nightly-maintenance-warning.service
runuser --user "$account" -- env HOME="$account_home" /usr/bin/python3 "$destination/maintenance.py" install-autostart
for unit in nightly-maintenance.service nightly-maintenance.timer nightly-maintenance-warning.timer; do
    install -o root -g root -m 0644 "$source_dir/$unit" "/etc/systemd/system/$unit"
done
systemd-analyze verify /etc/systemd/system/nightly-maintenance.service /etc/systemd/system/nightly-maintenance.timer
systemd-analyze verify /etc/systemd/system/nightly-maintenance-warning.service /etc/systemd/system/nightly-maintenance-warning.timer
systemctl daemon-reload
systemctl enable --now nightly-maintenance.timer nightly-maintenance-warning.timer
printf '\nEingerichtet fuer %s (%s). Kein sofortiger Update-Lauf oder Neustart.\n' "$account" "$account_home"
systemctl list-timers nightly-maintenance.timer --no-pager
