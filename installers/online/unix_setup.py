"""Embedded in both Unix installers by build_unix.py."""
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile

MARKER = ".gitgetit-install"
WRAPPER = "#!/bin/sh\n# GitGetIt launcher\n"


def check_file(path, prefix):
    if path.is_symlink() or (path.exists() and
                             (not path.is_file() or not path.read_bytes().startswith(prefix.encode()))):
        raise SystemExit(f"Move the existing {path} aside and retry.")


def unpack(options, folder):
    with open(sys.argv[1], "rb") as stream:
        stream.seek(-options["size"], os.SEEK_END)
        offset = stream.tell()
        if hashlib.sha256(stream.read()).hexdigest() != options["checksum"]:
            raise SystemExit("Installer checksum mismatch.")
        stream.seek(offset)
        with tarfile.open(fileobj=stream, mode="r|gz") as archive:
            for item in archive:
                if not item.isfile() or not item.name.startswith("GitGetIt-linux-x64/"):
                    raise SystemExit("Unexpected archive entry.")
                archive.extract(item, folder, filter="data")
    bundle = folder / "GitGetIt-linux-x64"
    required = ["resources/app/dist/index.html", "resources/app/electron/main.cjs",
                "resources/client-id", "resources/backend/desktop.py",
                "resources/backend/requirements-linux.txt"]
    if options["system"] == "Linux":
        required.extend(["gitgetit", "launch.sh"])
    if not all((bundle / name).is_file() for name in required):
        raise SystemExit("Incomplete GitGetIt release.")
    return bundle


def mac_app(options, folder, bundle):
    arch = {"x86_64": "x64", "arm64": "arm64"}.get(platform.machine())
    if not arch:
        raise SystemExit("This Mac requires an Intel or Apple silicon processor.")
    url, checksum = options["runtime"][arch]
    runtime = folder / "electron.zip"
    print(f"Downloading Electron for {arch}...", flush=True)
    subprocess.run(["/usr/bin/curl", "-fL", "--proto", "=https", "--proto-redir", "=https",
                    "-o", runtime, url], check=True)
    with runtime.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
            raise SystemExit("Electron checksum mismatch.")
    subprocess.run(["/usr/bin/ditto", "-x", "-k", runtime, folder], check=True)
    app = folder / "Electron.app"
    contents = app / "Contents"
    resources = contents / "Resources"
    (resources / "default_app.asar").unlink(missing_ok=True)
    shutil.copytree(bundle / "resources", resources, dirs_exist_ok=True)
    manifest = resources / "app/package.json"
    package = json.loads(manifest.read_text())
    package.update(productName="GitGetIt", main="mac.cjs")
    manifest.write_text(json.dumps(package))
    info = contents / "Info.plist"
    meta = plistlib.loads(info.read_bytes())
    meta.update(CFBundleDisplayName="GitGetIt", CFBundleName="GitGetIt",
                CFBundleIdentifier="app.gitgetit.desktop",
                CFBundleShortVersionString=package["version"], CFBundleVersion=package["version"])
    info.write_bytes(plistlib.dumps(meta))

    support = Path.home() / "Library/Application Support/GitGetIt"
    venv = support / f"python-{sys.version_info.major}.{sys.version_info.minor}"
    python = venv / "bin/python"
    requirements = resources / "backend/requirements-linux.txt"
    packages = [line for line in requirements.read_text().splitlines()
                if line.strip() and not line.startswith(("SecretStorage", "#"))]
    subprocess.run([sys.executable, "-m", "venv", venv], check=True)
    subprocess.run([python, "-m", "pip", "install", *packages], check=True)
    subprocess.run([python, "-c", "import tkinter, fastapi, keyring.backends.macOS, sqlalchemy, uvicorn"],
                   check=True)
    (resources / "app/mac.cjs").write_text(
        "process.env.GITGETIT_PYTHON = " + json.dumps(str(python)) + "\n"
        "process.env.GITHUB_CLIENT_ID ||= require('node:fs').readFileSync("
        "require('node:path').join(process.resourcesPath, 'client-id'), 'utf8').trim()\n"
        "require('./electron/main.cjs')\n")
    (resources / MARKER).touch()
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", app], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", app], check=True)
    return app


def main(options):
    if sys.version_info < (3, 12):
        raise SystemExit("Install Python 3.12 or newer with Tk and venv.")
    if sys.argv[2:] == ["--verify"]:
        with tempfile.TemporaryDirectory() as folder:
            unpack(options, Path(folder))
        print("Verified", options["system"], "payload")
        return
    if platform.system() != options["system"]:
        raise SystemExit("Wrong platform. This installer requires " + options["system"])
    if os.getuid() == 0:
        raise SystemExit("Run as your desktop user without sudo.")
    try:
        import tkinter
        import venv
        import ensurepip
    except ImportError:
        raise SystemExit("Install Python with Tk, venv and pip before installing GitGetIt.")

    mac = options["system"] == "Darwin"
    home = Path.home()
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    target = home / "Applications/GitGetIt.app" if mac else data / "opt/gitgetit"
    marker = target / "Contents/Resources" / MARKER if mac else target / MARKER
    if target.is_symlink() or (target.exists() and not marker.is_file()):
        raise SystemExit(f"Move the existing {target} aside and retry.")
    wrapper = home / ".local/bin/gitgetit"
    check_file(wrapper, WRAPPER)
    if not mac:
        if platform.machine() not in ("x86_64", "amd64"):
            raise SystemExit("This release requires Linux x86-64.")
        desktop = data / "applications/gitgetit.desktop"
        prefix = "[Desktop Entry]\nName=GitGetIt\n"
        check_file(desktop, prefix)
        desktop.parent.mkdir(parents=True, exist_ok=True)
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".gitgetit-", dir=target.parent) as work:
        folder = Path(work)
        bundle = unpack(options, folder)
        if mac:
            app = mac_app(options, folder, bundle)
            command = "open " + shlex.quote(str(target))
        else:
            app = bundle
            (app / MARKER).touch()
            command = shlex.quote(str(target / "launch.sh"))
        # Keep the previous app available until the complete replacement is ready.
        backup = folder / "previous"
        if target.exists():
            target.rename(backup)
        try:
            app.rename(target)
        except OSError:
            if backup.exists():
                backup.rename(target)
            raise

    wrapper.write_text(WRAPPER + 'exec ' + command + ' "$@"\n', newline="\n")
    wrapper.chmod(0o755)
    if not mac:
        executable = str(wrapper).replace("%", "%%")
        for char in ('\\', '"', '$', chr(96)):
            executable = executable.replace(char, '\\' + char)
        executable = executable.replace('\\', '\\\\')
        desktop.write_text(prefix + 'Type=Application\nTerminal=false\nCategories=Development;\n'
                           f'Exec="{executable}"\nIcon={target}/resources/app/dist/logo.png\n', newline="\n")
    print("Installed GitGetIt to", target)
    print("Launch from Applications or run", wrapper)
