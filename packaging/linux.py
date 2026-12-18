"""Assemble a portable Linux x86-64 desktop from a production UI and Electron ELF."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "frontend"
BACKEND = ROOT / "backend"
HERE = ROOT / "packaging"
parser = argparse.ArgumentParser()
parser.add_argument("--electron", type=Path, default=UI/"node_modules/electron/dist")
parser.add_argument("--include-public-client-id", action="store_true")
args = parser.parse_args()
runtime = args.electron
with (runtime/"electron").open("rb") as binary:
    signature = binary.read(20)
if signature[:6] != b"\x7fELF\x02\x01" or signature[18:] != b"\x3e\x00":
    raise SystemExit("Expected a Linux x86-64 Electron distribution. Supply --electron PATH.")
manifest = json.loads((UI/"package.json").read_text(encoding="utf-8"))
slug = "GitGetIt-linux-x64"
out = ROOT/"release"/(slug+".tar.gz")
out.parent.mkdir(exist_ok=True)
if not (UI/"dist/index.html").is_file():
    raise SystemExit("Build the frontend first.")
client_id = None
if args.include_public_client_id:
    from dotenv import dotenv_values
    client_id = dotenv_values(BACKEND / "app/.env", interpolate=False).get("GITHUB_CLIENT_ID") or ""
    if not re.fullmatch(r"(Iv1\.|Iv23|Ov23)[A-Za-z0-9]{16}", client_id):
        raise SystemExit("Expected a public GitHub application client ID.")

with tarfile.open(out, "w:gz", compresslevel=5) as archive:
    def add(name, source, executable=False):
        info = tarfile.TarInfo(slug+"/"+name)
        info.mode = 0o755 if executable else 0o644
        info.uid = info.gid = 0
        if isinstance(source, bytes):
            info.size = len(source)
            archive.addfile(info,io.BytesIO(source))
        else:
            info.size = source.stat().st_size
            with source.open("rb") as stream:
                archive.addfile(info,stream)

    for file in sorted(runtime.rglob("*")):
        if not file.is_file() or "resources" in file.relative_to(runtime).parts:
            continue
        name = file.relative_to(runtime).as_posix()
        add("gitgetit" if name=="electron" else name, file,
            name in ("electron","chrome-sandbox","chrome_crashpad_handler"))
    add("launch.sh",(HERE/"launch.sh").read_bytes().replace(b"\r\n",b"\n"),True)
    add("README.md",HERE/"README.md")
    if client_id:
        add("resources/client-id", client_id.encode("ascii"))
    for file in sorted((BACKEND/"app").rglob("*.py")):
        add("resources/backend/"+file.relative_to(BACKEND).as_posix(),file)
    for name in ("desktop.py","desktop_key.py"):
        add("resources/backend/"+name,BACKEND/name)
    add("resources/backend/requirements-linux.txt",HERE/"requirements-linux.txt")
    for name in ("electron/main.cjs","electron/preload.cjs","package.json"):
        add("resources/app/"+name,UI/name)
    compiled = UI/"dist"
    if 'src="./ui.js"' in (compiled/"index.html").read_text(encoding="utf-8"):
        assets = [compiled/name for name in ("index.html","ui.js","ui.css","logo.png","login_bg.jpg")]
    else:
        assets = sorted(compiled.rglob("*"))
    for file in assets:
        if file.is_file() and file.suffix in (".html",".css",".js",".png",".jpg",".svg",".woff2"):
            add("resources/app/"+file.relative_to(UI).as_posix(),file)
    for name in ("react","react-dom","scheduler"):
        add("resources/app/licenses/"+name+".txt", UI/"node_modules"/name/"LICENSE")

with out.open("rb") as data:
    checksum = hashlib.file_digest(data, "sha256").hexdigest()
Path(str(out)+".sha256").write_text(checksum+"  "+out.name+"\n",encoding="ascii")
print(out, out.stat().st_size, checksum)
