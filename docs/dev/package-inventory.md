# Package inventory

The generated Markdown files under `packages/` are reference lists for choosing apps on a future machine. They are not installation manifests. The filename uses the hostname, preserving previous machines' inventories when a new one is added. Changing a hostname starts another file; retire the previous file manually if desired.

## Capture and schedule

```bash
python3 scripts/sync-package-inventory.py
```

The nightly maintenance installer copies the collector to `/usr/local/lib/nightly-maintenance/` and sets its output to this checkout's `packages/` directory. At the start of the 02:00 run, it invokes the collector as the selected user, before logout and package updates. There is no separate inventory timer. The list therefore reflects the installed programs immediately before that night's updates.

For an existing maintenance installation, rerun the installer once:

```bash
sudo bash scripts/install-nightly-maintenance.sh "$USER"
```

Move the checkout or change the collector? Rerun the installer. The checkout must remain writable by the selected user. A sleeping/off machine follows the existing maintenance timer's wake/skip behavior.

## Included

- APT packages marked manual and currently installed. Ubuntu's baseline and libraries explicitly marked manual can also appear.
- Snap names and tracking channels, including runtime snaps.
- Flatpak applications with installation scope; no Flatpak runtime list.
- Homebrew explicitly requested formulae and casks.
- Global npm packages in each installed NVM Node version, plus the system/current npm installation where available.
- pipx applications, uv tools, Cargo-installed executables, Rustup toolchains and Dart global packages.
- Flutter SDK locations under `/opt/flutter` and `~/fvm/versions/`.

Optional package managers absent from the machine are omitted. No package installations, upgrades or network registry lookups are requested. Local package-manager bookkeeping may still occur when listing packages. Names are sorted and package versions omitted so ordinary upgrades do not rewrite the inventory.

Unmanaged apps/AppImages, arbitrary SDK locations, project dependencies, venv packages, external repositories, signing keys, application settings and credentials are not captured. The list is not a complete machine backup.

## Changes and failures

Identical contents leave the file untouched. A changed snapshot atomically replaces only this machine's file after every detected package manager has been queried successfully. A failed command or timeout preserves the previous snapshot and is reported in the maintenance journal; the remaining maintenance steps continue.

Snapshots are ordinary local Git changes. There are no automatic commits or pushes. Review, commit and push the latest list before retiring the machine. On-demand refresh remains available independently of the maintenance installer.
