"""Build a Windows x64 portable app from installed Python and a Windows Electron runtime."""
import argparse
import hashlib
import os
import re
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from dotenv import dotenv_values

root = Path(__file__).resolve().parents[1]
ui = root / "frontend"
api = root / "backend"
parser = argparse.ArgumentParser()
parser.add_argument("--electron-zip", type=Path)
args = parser.parse_args()
if sys.platform != "win32" or sys.prefix == sys.base_prefix:
    raise SystemExit("Use the backend Windows virtual environment.")
public = dotenv_values(api/"app/.env", interpolate=False).get("GITHUB_CLIENT_ID") or os.getenv("GITHUB_CLIENT_ID","")
if not re.fullmatch(r"(Iv1\.|Iv23|Ov23)[A-Za-z0-9]{16}", public):
    raise SystemExit("Supply a public GitHub App client ID.")
slug = "GitGetIt-windows-x64"
out = root/"release"/(slug+".zip")
out.parent.mkdir(exist_ok=True)
target = out.with_suffix(".partial")
runtime = Path(sys.base_prefix)
tag = f"python{sys.version_info.major}{sys.version_info.minor}"


def check_pe(data):
    offset = int.from_bytes(data[60:64],"little")
    if data[:2]!=b"MZ" or data[offset:offset+6]!=b"PE\0\0\x64\x86":
        raise ValueError("Expected an x64 Windows executable")


with ZipFile(target,"w",compression=ZIP_DEFLATED,compresslevel=3) as z:
    def add(name, data):
        if isinstance(data,Path):
            z.write(data,slug+"/"+name)
        else:
            z.writestr(slug+"/"+name,data)

    def tree(folder, dest, skip=()):
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder)
            if not path.is_file() or any(x in skip or x=="__pycache__" for x in rel.parts):
                continue
            if path.suffix in (".pyc",".pyo",".pdb") or path.name in (".env","direct_url.json"):
                continue
            add(dest+"/"+rel.as_posix(),path)

    def electron(name,data):
        if name.startswith("resources/"):
            return
        if name=="electron.exe":
            check_pe(data)
            name="GitGetIt.exe"
        add(name,data)

    if args.electron_zip:
        with ZipFile(args.electron_zip) as src:
            for item in src.infolist():
                if item.is_dir():
                    continue
                if Path(item.filename).anchor or ".." in Path(item.filename).parts:
                    raise ValueError("Invalid runtime path")
                electron(item.filename,src.read(item))
    else:
        dist=ui/"node_modules/electron/dist"
        for f in dist.rglob("*"):
            if f.is_file():
                electron(f.relative_to(dist).as_posix(),f.read_bytes())
    if slug+"/GitGetIt.exe" not in z.namelist():
        raise SystemExit("Supply a Windows Electron x64 distribution.")

    check_pe((runtime/"python.exe").read_bytes())
    for filename in ("python.exe","python3.dll",tag+".dll","vcruntime140.dll","vcruntime140_1.dll","LICENSE.txt"):
        add("resources/python/"+filename,runtime/filename)
    tree(runtime/"DLLs","resources/python/DLLs")
    tree(runtime/"tcl","resources/python/tcl")
    tree(runtime/"Lib","resources/python/Lib",{"site-packages","test","tests","idlelib","ensurepip","turtledemo"})
    tree(Path(sys.prefix)/"Lib/site-packages","resources/python/Lib/site-packages",{"pip","tests","test"})
    add("resources/python/"+tag+"._pth","DLLs\nLib\nLib/site-packages\n../backend\n")
    add("resources/client-id",public)
    for f in sorted((api/"app").rglob("*.py")):
        add("resources/backend/"+f.relative_to(api).as_posix(),f)
    for name in ("desktop.py","desktop_key.py"):
        add("resources/backend/"+name,api/name)
    for name in ("electron/main.cjs","electron/preload.cjs","package.json"):
        add("resources/app/"+name,ui/name)
    dist = ui/"dist"
    if 'src="./ui.js"' in (dist/"index.html").read_text(encoding="utf-8"):
        for name in ("index.html","ui.js","ui.css","login_bg.jpg","logo.png"):
            add("resources/app/dist/"+name,dist/name)
    else:
        tree(dist,"resources/app/dist")
    for name in ("react","react-dom","scheduler"):
        add("resources/app/licenses/"+name+".txt",ui/"node_modules"/name/"LICENSE")
    add("Open in browser.cmd", '@echo off\r\ncd /d "%~dp0"\r\n"resources\\python\\python.exe" -B "resources\\backend\\browser_start.py"\r\nif errorlevel 1 pause\r\n')
    add("resources/backend/browser_start.py",(root/"packaging/browser_start.py"))
    add("README.txt","Extract the entire ZIP. Double-click GitGetIt.exe. Keep resources beside the executable.\r\nIf the desktop window cannot start, close it and run Open in browser.cmd. Keep its terminal open and use Ctrl+C to stop.\r\nYour account cache stays in LocalAppData. Login requires a GitHub connection.\r\n")

with ZipFile(target) as z:
    failed=z.testzip()
    if failed:
        raise ValueError(failed)
    assert not any(n.endswith((".env",".sqlite3")) for n in z.namelist())
target.replace(out)
with out.open("rb") as f:
    digest=hashlib.file_digest(f,"sha256").hexdigest()
out.with_suffix(".zip.sha256").write_text(digest+"  "+out.name+"\n",encoding="ascii")
print(out,out.stat().st_size,digest)
