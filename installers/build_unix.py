"""Build and smoke-test an offline desktop installer on the target Unix OS."""
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
UI = ROOT / "frontend"
ELECTRON = UI / "node_modules/electron/dist"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def freeze(work, resources):
    run(sys.executable, "-m", "PyInstaller", "--onedir", "--name=gitgetit-worker",
        "--paths", ROOT / "backend", "--collect-submodules=uvicorn",
        "--collect-submodules=keyring.backends", "--hidden-import=sqlalchemy.dialects.sqlite.pysqlite",
        "--copy-metadata=keyring", "--specpath", work, "--workpath", work / "build",
        "--distpath", work / "dist", HERE / "worker.py", cwd=work)
    (work / "dist/gitgetit-worker").rename(resources / "backend")


def install_app(resources, client_id):
    app = resources / "app"
    (resources / "default_app.asar").unlink(missing_ok=True)
    (resources / "client-id").write_text(client_id, encoding="ascii")
    (app / "electron").mkdir(parents=True)
    for name in ("main.cjs", "preload.cjs"):
        shutil.copy2(UI / "electron" / name, app / "electron")
    package = json.loads((UI / "package.json").read_text())
    package["productName"] = "GitGetIt"
    (app / "package.json").write_text(json.dumps(package))
    shutil.copytree(UI / "dist", app / "dist")
    (app / "licenses").mkdir()
    for module in ("react", "react-dom", "scheduler"):
        shutil.copyfile(UI / "node_modules" / module / "LICENSE", app / "licenses" / (module + ".txt"))
    return package["version"]


def smoke_test(resources, work):
    worker = resources / "backend/gitgetit-worker"
    ui = resources / "app/dist"
    env = dict(os.environ, GITHUB_CLIENT_ID=(resources / "client-id").read_text(),
               XDG_DATA_HOME=str(work / "test-data"), PATH="/usr/bin:/bin", PIP_NO_INDEX="1")
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "GITGETIT_PYTHON"):
        env.pop(key, None)
    run(worker, "--check", env=env, timeout=240)
    run(worker, "--key", "--help", env=env, timeout=240)
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with subprocess.Popen([worker, "--test-desktop", "--ui", ui], env=env, cwd=worker.parent,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            port = int(proc.stdout.readline().removeprefix("PORT="))
            origin = f"http://127.0.0.1:{port}"
            for attempt in range(60):
                try:
                    with client.open(origin + "/health", timeout=3) as response:
                        if json.load(response)["status"] != "healthy":
                            raise RuntimeError("Unhealthy server")
                    break
                except OSError:
                    if proc.poll() is not None or attempt == 59:
                        raise
                    time.sleep(.25)
            with client.open(origin + "/ui/", timeout=5) as response:
                if b"GitGetIt" not in response.read():
                    raise RuntimeError("Missing desktop UI")
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
        if proc.returncode:
            raise RuntimeError("Backend shutdown failed")


def linux_installer(app, output):
    payload = output.with_suffix(".tar.gz")
    with tarfile.open(payload, "w:gz", compresslevel=4) as archive:
        archive.add(app, arcname="GitGetIt")
    template = (HERE / "linux-header.sh").read_text(encoding="utf-8")
    header = template.replace("@SIZE@", str(payload.stat().st_size)).replace("@SHA256@", digest(payload))
    with output.open("wb") as stream, payload.open("rb") as source:
        stream.write((header.rstrip() + "\n").encode())
        shutil.copyfileobj(source, stream)
    output.chmod(0o755)


def mac_signing_targets(frameworks):
    # Intel Electron can ship unsigned tools with no filename extension.
    # Bundle executables are signed with their enclosing app or framework.
    for path in frameworks.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_dir():
            if path.suffix in {".framework", ".app", ".xpc", ".appex"}:
                yield path
        elif path.is_file() and (path.parent.name == "Helpers" or
                                 path.suffix in {".dylib", ".so", ".node"}):
            kind = subprocess.check_output(["/usr/bin/file", "-b", path], text=True)
            if "Mach-O" in kind:
                yield path


def sign_mac_app(app):
    # Sign loose binaries before their enclosing bundles and the outer app.
    frameworks = app / "Contents/Frameworks"
    targets = sorted(mac_signing_targets(frameworks), key=lambda path: (-len(path.parts), str(path)))
    for target in targets:
        check = subprocess.run(["codesign", "--verify", target], capture_output=True, text=True)
        if check.returncode:
            print(f"Signing {target.relative_to(app)}: {check.stderr.strip()}", flush=True)
            run("codesign", "--force", "--sign", "-", target)
            run("codesign", "--verify", "--verbose=2", target)
    run("codesign", "--force", "--sign", "-", app)
    run("codesign", "--verify", "--deep", "--verbose=2", app)


def create_dmg(source, output):
    # A busy macOS runner may leave an incomplete image. Each attempt gets
    # its own path so only a successfully verified image can be published.
    delays = (2, 4, 8, 16)
    for attempt in range(len(delays) + 1):
        candidate = output.with_name(f"attempt-{attempt + 1}.dmg")
        result = subprocess.run(
            ["hdiutil", "create", "-volname", "GitGetIt", "-srcfolder", source,
             "-format", "UDZO", candidate],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        print(result.stdout, end="", flush=True)
        if result.returncode == 0:
            run("hdiutil", "verify", candidate)
            candidate.replace(output)
            return
        if "resource busy" not in result.stdout.lower() or attempt == len(delays):
            result.check_returncode()
        delay = delays[attempt]
        print(f"Disk image resource busy. Retrying in {delay}s "
              f"(attempt {attempt + 2} of {len(delays) + 1}).", flush=True)
        time.sleep(delay)


def mac_installer(app, version, output):
    info = app / "Contents/Info.plist"
    meta = plistlib.loads(info.read_bytes())
    meta.update(CFBundleDisplayName="GitGetIt", CFBundleName="GitGetIt",
                CFBundleIdentifier="app.gitgetit.desktop", CFBundleShortVersionString=version,
                CFBundleVersion=version)
    info.write_bytes(plistlib.dumps(meta))
    sign_mac_app(app)
    (app.parent / "Applications").symlink_to("/Applications")
    create_dmg(app.parent, output)


def main():
    mac = sys.platform == "darwin"
    machine = platform.machine()
    if (sys.platform, machine) not in {("linux", "x86_64"), ("darwin", "arm64"), ("darwin", "x86_64")}:
        raise SystemExit("Build on Linux x64, Apple silicon or Intel macOS.")
    arch = "x64" if machine == "x86_64" else "arm64"
    client_id = os.getenv("GITHUB_CLIENT_ID")
    if not client_id:
        from dotenv import dotenv_values
        client_id = dotenv_values(ROOT / "backend/app/.env", interpolate=False).get("GITHUB_CLIENT_ID")
    if not re.fullmatch(r"(Iv1\.|Iv23|Ov23)[A-Za-z0-9]{16}", client_id or ""):
        raise SystemExit("Set GITHUB_CLIENT_ID to a public GitHub App client ID.")
    if not (UI / "dist/index.html").is_file():
        raise SystemExit("Build the frontend first.")
    runtime = ELECTRON / ("Electron.app/Contents/MacOS/Electron" if mac else "electron")
    if not os.access(runtime, os.X_OK):
        raise SystemExit("Install Electron on this build machine first.")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as folder:
        work = Path(folder)
        if mac:
            app = work / "image/GitGetIt.app"
            shutil.copytree(ELECTRON / "Electron.app", app, symlinks=True)
            resources = app / "Contents/Resources"
            output = work / f"GitGetIt-macos-{arch}.dmg"
        else:
            app = work / "GitGetIt"
            shutil.copytree(ELECTRON, app, symlinks=True)
            (app / "electron").rename(app / "gitgetit")
            resources = app / "resources"
            output = work / "GitGetIt-linux-x64.sh"
        version = install_app(resources, client_id)
        freeze(work, resources)
        smoke_test(resources, work)
        if mac:
            mac_installer(app, version, output)
        else:
            linux_installer(app, output)
            run("sh", output, "--verify")
        result = output.replace(HERE / output.name)
        Path(str(result) + ".sha256").write_text(f"{digest(result)}  {result.name}\n", encoding="ascii")
        print("Built", result)


if __name__ == "__main__":
    main()
