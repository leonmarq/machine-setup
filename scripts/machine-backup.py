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
import time
from urllib.parse import quote, urlencode, urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

LOGIN_TIMEOUT_SECONDS = 20 * 60
POLL_INTERVAL_SECONDS = 1
REQUEST_TIMEOUT_SECONDS = 30
CLIENT_NAME = "Linux-Laptop"
RCLONE_CONNECTIONS = 2
RCLONE_ARGUMENTS = "serve restic --stdio --b2-hard-delete --disable-http2 --low-level-retries 20"
CACHE_EXCLUDES = ["Cache", "Cache_Data", "CachedData", "CachedExtensionVSIXs", "CachedProfilesData",
                  "CachedConfigurations", "CachedExtensions", "Code Cache", "GPUCache", "DawnCache",
                  "DawnGraphiteCache", "DawnWebGPUCache", "GrShaderCache", "ShaderCache",
                  "Service Worker/CacheStorage"]
HOME = Path.home()
CONFIG_DIR = HOME / ".config/machine-backup"
CONFIG_FILE = CONFIG_DIR / "config.json"
PASSWORD_FILE = CONFIG_DIR / "password"
STATE_DIR = HOME / ".local/state/machine-backup"
SOURCE_NAMES = ["Code", "Strainvent", ".gnupg", ".config", ".local/share/keyrings", ".gitconfig",
                ".android/debug.keystore"]
EXCLUDES = ["node_modules", ".dart_tool", "build", "target", ".gradle/caches", "Pods", ".venv",
            ".next", "dist", "__pycache__", ".cache", *CACHE_EXCLUDES, ".sync_*.db*", ".nextcloudsync.log",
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


def server_url():
    _, data = rclone_config()
    url = urlsplit(data["nextcloud"]["url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise RuntimeError("Eine gültige Nextcloud-HTTPS-Adresse ist erforderlich.")
    if "/remote.php/" not in url.path:
        raise RuntimeError("Nextcloud-Adresse bitte prüfen; WebDAV-Pfad nicht erkannt.")
    prefix = url.path.split("/remote.php/", 1)[0].rstrip("/")
    return f"https://{url.netloc}{prefix}"


def require_same_server(url, server):
    candidate, expected = urlsplit(url), urlsplit(server)
    if (candidate.scheme != "https" or candidate.username or candidate.password
            or candidate.hostname != expected.hostname
            or (candidate.port or 443) != (expected.port or 443)
            or not (candidate.path == expected.path or candidate.path.startswith(expected.path + "/"))):
        raise RuntimeError("Die Anmeldung verweist auf eine andere Server-Adresse; abgebrochen.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def post_json(url, fields=None, pending_ok=False):
    request = Request(url, data=urlencode(fields or {}).encode(), headers={
        "User-Agent": CLIENT_NAME, "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.load(response)
    except HTTPError as error:
        if pending_ok and error.code == 404:
            return None
        raise RuntimeError(f"Nextcloud-Anmeldung fehlgeschlagen (HTTP {error.code}).") from None
    except URLError:
        raise RuntimeError("Nextcloud konnte für die Anmeldung nicht sicher erreicht werden.") from None


def save_remote_credentials(password, login_name, server):
    path, data = rclone_config()
    result = subprocess.run(["rclone", "obscure", "-"], input=password, capture_output=True,
                            text=True, check=True)
    data["nextcloud"]["pass"] = result.stdout.strip()
    data["nextcloud"]["user"] = login_name
    data["nextcloud"]["url"] = server.rstrip("/") + "/remote.php/dav/files/" + quote(login_name, safe="") + "/"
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


def remote_connected():
    try:
        result = subprocess.run(["rclone", "lsf", "nextcloud:", "--max-depth", "1",
            "--contimeout", "15s", "--timeout", "30s", "--retries", "1"],
            capture_output=True, timeout=REQUEST_TIMEOUT_SECONDS)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def browser_login():
    if remote_connected():
        print("Nextcloud ist bereits verbunden; die Freigabe bleibt erhalten.")
        return
    server = server_url()
    flow = post_json(server + "/index.php/login/v2")
    try:
        login_url = flow["login"]
        endpoint = flow["poll"]["endpoint"]
        token = flow["poll"]["token"]
        if not all(isinstance(value, str) and value for value in (login_url, endpoint, token)):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise RuntimeError("Nextcloud hat keinen gültigen Anmeldeablauf geliefert.") from None
    require_same_server(login_url, server)
    require_same_server(endpoint, server)
    print("Melde dich im Browser an und bestätige den Zugriff für das Rechner-Backup.", flush=True)
    subprocess.run(["xdg-open", login_url], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=True, timeout=REQUEST_TIMEOUT_SECONDS)
    deadline = time.monotonic() + LOGIN_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        credentials = post_json(endpoint, {"token": token}, pending_ok=True)
        if credentials is not None:
            try:
                approved_server = credentials["server"].rstrip("/")
                login_name, password = credentials["loginName"], credentials["appPassword"]
                if approved_server != server or not all(isinstance(value, str) and value for value in (login_name, password)):
                    raise ValueError
            except (KeyError, TypeError, ValueError, AttributeError):
                raise RuntimeError("Nextcloud hat keine gültigen Zugangsdaten geliefert.") from None
            save_remote_credentials(password, login_name, approved_server)
            return
        time.sleep(POLL_INTERVAL_SECONDS)
    raise RuntimeError("Anmeldung abgelaufen. Bitte den Assistenten erneut starten.")


def configure():
    if CONFIG_FILE.exists() or PASSWORD_FILE.exists():
        raise RuntimeError("Die Backup-Konfiguration existiert bereits; Passwort bleibt unverändert.")
    password = sys.stdin.readline().rstrip("\n")
    if len(password) < 20:
        raise RuntimeError("Bitte ein einzigartiges Backup-Passwort mit mindestens 20 Zeichen verwenden.")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    CONFIG_DIR.chmod(0o700)
    with open(PASSWORD_FILE, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as handle:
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
    options = []
    if data["repository"].startswith("rclone:"):
        options = ["-o", f"rclone.connections={RCLONE_CONNECTIONS}", "-o", f"rclone.args={RCLONE_ARGUMENTS}"]
    return subprocess.run([executable, *options, *arguments], env=env, check=True,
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
        except KeyboardInterrupt:
            status["outcome"] = "interrupted"
            raise
        except Exception:
            status["outcome"] = "failed"
            write_json(STATE_DIR / "last-failure.json", status)
            raise
        finally:
            write_json(STATE_DIR / "status.json", status)


def verify():
    restic("unlock")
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
    parser.add_argument("action", choices=["plan", "login", "configure",
                                          "init", "backup", "verify", "snapshots", "restore"])
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    if args.action == "login":
        browser_login()
    elif args.action == "plan":
        data = config()
        print("Ziel: " + data["repository"].removeprefix("rclone:"))
        print("\nDiese Ordner und Dateien werden gesichert:")
        for source in data["sources"]:
            print("  " + source)
        print("\nAusgelassen: Abhängigkeiten, Caches, Build-Verzeichnisse und die lokale Backup-Passwortdatei.")
        print("Dazu gehören auch Ordner namens build, dist und target. Downloads sind nicht enthalten.")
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
    except KeyboardInterrupt:
        print("Anmeldung bzw. Sicherung abgebrochen.", file=sys.stderr)
        sys.exit(130)
    except (RuntimeError, OSError, ValueError) as error:
        print(f"Datensicherung: {error}", file=sys.stderr)
        sys.exit(1)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        print("Datensicherung: Ein lokaler Befehl ist fehlgeschlagen oder abgelaufen.", file=sys.stderr)
        sys.exit(1)
