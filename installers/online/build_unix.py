"""Create standalone shell installers from the verified desktop release."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import tarfile

here = Path(__file__).resolve().parent
root = here.parents[1]
linux = root / "release/GitGetIt-linux-x64.tar.gz"
electron = root / "frontend/node_modules/electron"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(name, system, payload, size, checksum, runtime=None):
    output = here / name
    header = """#!/bin/sh
set -eu
python=${GITGETIT_SYSTEM_PYTHON:-python3}
command -v "$python" >/dev/null || { echo 'Install Python 3.12 or newer with Tk and venv.' >&2; exit 1; }
exec "$python" - "$0" "$@" <<'GITGETIT_PYTHON_END'
"""
    settings = dict(system=system, size=size, checksum=checksum, runtime=runtime)
    header += f"options = {settings!r}\n"
    header += (here / "unix_setup.py").read_text(encoding="utf-8")
    header += "\nmain(options)\nGITGETIT_PYTHON_END\n"
    with output.open("wb") as target:
        target.write(header.encode("utf-8"))
        shutil.copyfileobj(payload, target)
    output.chmod(0o755)
    Path(str(output) + ".sha256").write_text(
        f"{digest(output)}  {name}\n", encoding="ascii", newline="\n")
    print(name, output.stat().st_size)


expected = Path(str(linux) + ".sha256").read_text().split()[0]
if digest(linux) != expected:
    raise SystemExit("Linux release checksum mismatch")
with linux.open("rb") as source:
    build("GitGetIt-linux-x64.sh", "Linux", source, linux.stat().st_size, expected)

# Only the platform-independent app, Python sources and public client ID cross over.
mac = io.BytesIO()
with tarfile.open(linux) as source, tarfile.open(fileobj=mac, mode="w:gz") as target:
    for item in source:
        relative = item.name.removeprefix("GitGetIt-linux-x64/")
        if relative == "resources/client-id" or relative.startswith(("resources/app/", "resources/backend/")):
            target.addfile(item, source.extractfile(item))

version = json.loads((electron / "package.json").read_text())["version"]
checksums = json.loads((electron / "checksums.json").read_text())
runtime = {}
for arch in ("arm64", "x64"):
    filename = f"electron-v{version}-darwin-{arch}.zip"
    runtime[arch] = (f"https://github.com/electron/electron/releases/download/v{version}/{filename}",
                     checksums[filename])
size = mac.tell()
mac.seek(0)
build("GitGetIt-macos.command", "Darwin", mac, size, hashlib.sha256(mac.getbuffer()).hexdigest(), runtime)
