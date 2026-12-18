"""Exercise the extracted portable worker and browser fallback on Windows."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

archive=Path(__file__).resolve().parents[1]/"release"/"GitGetIt-windows-x64.zip"
while not archive.exists() and archive.with_suffix(".partial").exists():
    time.sleep(2)
with archive.open("rb") as f:
    digest=hashlib.file_digest(f,"sha256").hexdigest()
assert digest==archive.with_suffix(".zip.sha256").read_text().split()[0]
with tempfile.TemporaryDirectory(prefix="GitGetIt smoke ") as folder:
    root=Path(folder)/archive.stem
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    print("Extracted",root,flush=True)
    resources=root/"resources"
    python=resources/"python/python.exe"
    api=resources/"backend"
    ui=resources/"app/dist"
    env=dict(os.environ,LOCALAPPDATA=folder,APPDATA=folder,GITHUB_CLIENT_ID="test-client",GITGETIT_TEST_ONLY="1")
    env["PATH"]=os.path.join(os.environ["SystemRoot"],"System32")
    env.pop("PYTHONPATH",None)
    env.pop("PYTHONHOME",None)
    assert (root/"GitGetIt.exe").is_file()
    subprocess.run([python,"-B","-c","import tkinter,desktop_key,desktop,sys;from app.auth.credentials import backend; backend(); print(tkinter.Tcl().eval('info patchlevel'));print(sys.path)"],cwd=api,env=env,check=True)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for fallback in (False,True):
        args=["browser_start.py"] if fallback else ["desktop.py","--desktop","--ui",str(ui)]
        with subprocess.Popen([python,"-B",*args],cwd=api,env=env,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            try:
                line=proc.stdout.readline().strip()
                assert line,proc.poll()
                url=line.split()[-1].removesuffix("/ui/") if fallback else "http://127.0.0.1:"+line.split("=")[1]
                for i in range(15):
                    try:
                        assert json.load(opener.open(url+"/health",timeout=3))["status"]=="healthy"
                        break
                    except OSError:
                        time.sleep(.25)
                page=opener.open(url+"/ui/",timeout=5).read()
                assert b"GitGetIt" in page
                if b"ui.js" in page:
                    js=opener.open(url+"/ui/ui.js",timeout=5).read()
                    assert b"Categorize issues" in js and b"Find duplicates" in js
                print("Browser fallback" if fallback else "Desktop worker", "passed",flush=True)
            finally:
                if fallback:
                    proc.terminate()
                else:
                    proc.stdin.close()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    raise
                if not fallback:
                    assert proc.returncode==0
print("Verified",digest)
