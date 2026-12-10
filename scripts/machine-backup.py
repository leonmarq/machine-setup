#!/usr/bin/env python3
import argparse
import configparser
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

HOME = Path.home()
CONFIG_DIR = HOME / ".config/machine-backup"
CONFIG_FILE = CONFIG_DIR / "config.json"
PASSWORD_FILE = CONFIG_DIR / "password"
STATE_DIR = HOME / ".local/state/machine-backup"
SOURCE_NAMES = ["Code", "Strainvent", "Trainvent", "Dokumente", "Documents", "Bilder", "Pictures",
                "Desktop", "Schreibtisch", "Musik", "Music", "Videos", ".ssh", ".gnupg", ".config",
                ".local/share/keyrings", ".aws", ".kube", ".gitconfig", ".npmrc", ".netrc", ".pypirc",
                ".gradle/gradle.properties", ".android/debug.keystore"]
EXCLUDES = ["node_modules", ".dart_tool", "build", "target", ".gradle/caches", "Pods", ".venv",
            ".next", "dist", "__pycache__", ".cache", ".sync_*.db*", ".nextcloudsync.log",
            str(PASSWORD_FILE)]
PATH = os.pathsep.join([str(HOME / ".local/bin"), "/home/linuxbrew/.linuxbrew/bin",
                       "/usr/local/bin", "/usr/bin", "/bin"])


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def config():
    return json.loads(CONFIG_FILE.read_text())


def rclone_config():
    path = HOME / ".config/rclone/rclone.conf"
    data = configparser.ConfigParser(interpolation=None)
    data.read(path)
    if not data.has_section("nextcloud") or data["nextcloud"].get("type") != "webdav":
        raise RuntimeError("Der bestehende Nextcloud-WebDAV-Anschluss fehlt.")
    return path, data


def repair_remote():
    path, data = rclone_config()
    password = sys.stdin.readline().rstrip("\n")
    if not password:
        raise RuntimeError("Kein Nextcloud-App-Passwort eingegeben.")
    result = subprocess.run(["rclone", "obscure", "-"], input=password, capture_output=True,
                            text=True, check=True)
    data["nextcloud"]["pass"] = result.stdout.strip()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            data.write(handle)
        subprocess.run(["rclone", "--config", str(temporary), "lsf", "nextcloud:", "--max-depth", "1",
                        "--contimeout", "15s", "--timeout", "30s", "--retries", "1"],
                       stdout=subprocess.DEVNULL, check=True)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print("Nextcloud-Zugang geprüft und lokal gespeichert.")


def configure():
    if CONFIG_FILE.exists() or PASSWORD_FILE.exists():
        raise RuntimeError("Die Backup-Konfiguration existiert bereits; Passwort bleibt unverändert.")
    password = sys.stdin.readline().rstrip("\n")
    if len(password) < 20:
        raise RuntimeError("Bitte ein einzigartiges Backup-Passwort mit mindestens 20 Zeichen verwenden.")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    CONFIG_DIR.chmod(0o700)
    with PASSWORD_FILE.open("x", opener=lambda name, flags: os.open(name, flags, 0o600)) as handle:
        handle.write(password + "\n")
    host = re.sub(r"[^a-z0-9._-]+", "-", socket.gethostname().lower())
    write_json(CONFIG_FILE, {"repository": f"rclone:nextcloud:Backups/Encrypted/{host}",
        "sources": [str(HOME / name) for name in SOURCE_NAMES if (HOME / name).exists()],
        "excludes": EXCLUDES})
    (CONFIG_DIR / "restore-probe.txt").write_text(secrets.token_hex(32) + "\n")
    print("Verschlüsselte Sicherung vorbereitet.")


def restic(*arguments, capture=False):
    data = config()
    executable = shutil.which("restic", path=PATH)
    if not executable:
        raise RuntimeError("Restic fehlt. Bitte zuerst installieren.")
    env = dict(os.environ, PATH=PATH, RESTIC_REPOSITORY=data["repository"],
               RESTIC_PASSWORD_FILE=str(PASSWORD_FILE))
    for name in ("RESTIC_PASSWORD", "RESTIC_PASSWORD_COMMAND", "RESTIC_REPOSITORY_FILE"):
        env.pop(name, None)
    return subprocess.run([executable, *arguments], env=env, check=True,
                          capture_output=capture, text=True)


def initialize():
    try:
        restic("snapshots", "--json", capture=True)
    except subprocess.CalledProcessError:
        restic("init")


def backup():
    data = config()
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE_DIR / "backup.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Eine Datensicherung läuft bereits.")
        status = {"id": datetime.now().astimezone().isoformat(), "outcome": "running"}
        write_json(STATE_DIR / "status.json", status)
        try:
            sources = [source for source in data["sources"] if Path(source).exists()]
            if not sources or len(sources) != len(data["sources"]):
                raise RuntimeError("Ein Quellordner fehlt; bitte den Backup-Umfang prüfen.")
            args = ["backup", "--tag", "machine-backup"]
            for pattern in data["excludes"]:
                args.extend(["--exclude", pattern])
            restic(*args, "--", *sources)
            status["outcome"] = "success"
        except Exception:
            status["outcome"] = "failed"
            write_json(STATE_DIR / "last-failure.json", status)
            raise
        finally:
            write_json(STATE_DIR / "status.json", status)


def verify():
    restic("check")
    probe = CONFIG_DIR / "restore-probe.txt"
    if not probe.exists():
        raise RuntimeError("Die Datei für die Probe-Wiederherstellung fehlt.")
    with tempfile.TemporaryDirectory(prefix="backup-restore-test-") as temporary:
        restic("restore", "latest", "--tag", "machine-backup", "--target", temporary,
               "--include", str(probe))
        restored = Path(temporary) / probe.relative_to("/")
        if restored.read_bytes() != probe.read_bytes():
            raise RuntimeError("Probe-Wiederherstellung stimmt nicht mit dem Original überein.")
    print("Repository geprüft; Probe-Datei erfolgreich wiederhergestellt und verglichen.")


def restore(target):
    target = target.expanduser().absolute()
    if target.exists() and any(target.iterdir()):
        raise RuntimeError("Für die Wiederherstellung bitte einen leeren Zielordner wählen.")
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    target.chmod(0o700)
    restic("restore", "latest", "--tag", "machine-backup", "--target", str(target))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["plan", "security-url", "repair-remote", "configure",
                                          "init", "backup", "verify", "snapshots", "restore"])
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    if args.action == "security-url":
        _, data = rclone_config()
        url = urlsplit(data["nextcloud"]["url"])
        if url.scheme != "https" or not url.hostname:
            raise RuntimeError("Nextcloud-Adresse bitte prüfen; HTTPS erforderlich.")
        print(f"https://{url.netloc}/settings/user/security")
    elif args.action == "plan":
        data = config()
        print("Ziel: " + data["repository"].removeprefix("rclone:"))
        print("\nDiese Ordner und Dateien werden gesichert:")
        for source in data["sources"]:
            print("  " + source)
        print("\nAusgelassen: Abhängigkeiten, Caches, Build-Verzeichnisse und die lokale Backup-Passwortdatei.")
        print("Dazu gehören auch Ordner namens build, dist und target. Downloads sind nicht enthalten.")
    elif args.action == "repair-remote":
        repair_remote()
    elif args.action == "configure":
        configure()
    elif args.action == "init":
        initialize()
    elif args.action == "backup":
        backup()
    elif args.action == "verify":
        verify()
    elif args.action == "snapshots":
        restic("snapshots", "--tag", "machine-backup")
    elif args.action == "restore":
        if args.target is None:
            parser.error("--target ist für restore erforderlich")
        restore(args.target)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Datensicherung: {error}", file=sys.stderr)
        sys.exit(1)
