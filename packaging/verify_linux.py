"""Check the release and run its extracted Python server without using the real cache."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

archive = Path(sys.argv[1]).resolve()
expected = Path(str(archive)+".sha256").read_text().split()[0]
with archive.open("rb") as f:
    assert hashlib.file_digest(f, "sha256").hexdigest() == expected
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    with tarfile.open(archive) as tf:
        seen = set()
        for member in tf:
            assert member.isfile() and member.name.startswith(archive.name[:-7]+"/")
            name = member.name.split("/",1)[1]
            assert name not in seen and ".." not in Path(name).parts
            seen.add(name)
            assert not name.endswith((".env",".sqlite3",".pyc",".exe",".map")) and "node_modules" not in name
            if name in ("gitgetit","chrome_crashpad_handler","chrome-sandbox","launch.sh"):
                assert member.mode == 0o755
                if name=="launch.sh":
                    script = tf.extractfile(member).read()
                    assert script.startswith(b"#!/bin/sh\n") and b"\r" not in script
                else:
                    prefix = tf.extractfile(member).read(20)
                    assert prefix[:5]==b"\x7fELF\x02" and prefix[18:]==b"\x3e\x00"
            if name.startswith(("resources/backend/","resources/app/")):
                tf.extract(member, root, filter="data")
        assert {"gitgetit","chrome_crashpad_handler","chrome-sandbox","launch.sh","resources.pak",
                "locales/en-US.pak","resources/app/electron/preload.cjs",
                "resources/app/electron/main.cjs","resources/backend/desktop_key.py"} <= seen
        print(len(seen),"archive entries checked")
    resources = root / archive.name[:-7] / "resources"
    assert json.loads((resources/"app/package.json").read_text())["main"]=="electron/main.cjs"
    env = dict(os.environ, LOCALAPPDATA=temp, XDG_DATA_HOME=temp, HOME=temp, GITHUB_CLIENT_ID="smoke-fixture")
    with subprocess.Popen([sys.executable,"-B","desktop.py","--desktop","--ui",str(resources/"app/dist")],
            cwd=resources/"backend",env=env,stdout=subprocess.PIPE,stdin=subprocess.PIPE,text=True) as proc:
        try:
            port = int(proc.stdout.readline().strip().split("=")[1])
            origin = f"http://127.0.0.1:{port}"
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def get(path):
                with opener.open(origin+path,timeout=4) as r:
                    return r.read()
            for attempt in range(10):
                try:
                    assert json.loads(get("/health"))["status"]=="healthy"
                    break
                except OSError:
                    time.sleep(0.25)
            import re
            page = get("/ui/")
            scripts = re.findall(rb'src="(.*?)"',page)
            assert scripts
            for asset in scripts:
                js = get("/ui/"+asset.decode().removeprefix("./"))
                assert b"Switch Account" not in js and b"@maya-chen" not in js
            assert get("/ui/logo.png").startswith(b"\x89PNG")
            print("Packaged server health and UI passed")
        finally:
            proc.stdin.close()
            try:
                assert proc.wait(timeout=12)==0
            except subprocess.TimeoutExpired:
                proc.terminate()
                raise
print("Shutdown passed. SHA-256",expected)
