"""Install and uninstall in an isolated directory without creating shell entries."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request
from zipfile import ZipFile
from zlib import crc32

here = Path(__file__).resolve().parent
setup = here / "GitGetIt-Setup-windows-x64.exe"
archive = here.parent / "release/GitGetIt-windows-x64.zip"

with tempfile.TemporaryDirectory(prefix="GitGetIt test ") as temp:
    target = Path(temp) / "App"
    # NSIS requires an unquoted /D at the very end, including paths with spaces.
    print("Testing installation in", target, flush=True)
    subprocess.run(f'"{setup}" /S /PORTABLE /D={target}', check=True, timeout=900)
    assert (target / "Uninstall.exe").is_file()
    with ZipFile(archive) as release:
        for item in release.infolist():
            path = target / item.filename.removeprefix(archive.stem + "/")
            with path.open("rb") as stream:
                checksum = 0
                while block := stream.read(1024 * 1024):
                    checksum = crc32(block, checksum)
            assert checksum == item.CRC, path
        print(len(release.filelist), "installed files verified", flush=True)

    resources = target / "resources"
    env = dict(os.environ, LOCALAPPDATA=temp, APPDATA=temp, GITGETIT_TEST_ONLY="1",
               GITHUB_CLIENT_ID=(resources / "client-id").read_text().strip())
    command = [resources / "python/python.exe", "-B", "desktop.py",
               "--desktop", "--ui", resources / "app/dist"]
    with subprocess.Popen(command, cwd=resources / "backend", env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, creationflags=subprocess.CREATE_NO_WINDOW) as worker:
        try:
            port = int(worker.stdout.readline().removeprefix("PORT="))
            origin = f"http://127.0.0.1:{port}"
            client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for attempt in range(30):
                try:
                    with client.open(origin + "/health", timeout=3) as response:
                        assert json.load(response)["status"] == "healthy"
                    break
                except OSError:
                    if attempt == 29:
                        raise
                    time.sleep(.25)
            with client.open(origin + "/ui/", timeout=5) as response:
                assert b"GitGetIt" in response.read()
            print("Installed backend and UI passed", flush=True)
        finally:
            worker.stdin.close()
            try:
                worker.wait(timeout=15)
            except subprocess.TimeoutExpired:
                worker.kill()
                raise
        assert worker.returncode == 0

    keep = target / "personal.txt"
    keep.touch()
    subprocess.run([target / "Uninstall.exe", "/S"], check=True, timeout=90)
    for attempt in range(180):
        if list(target.iterdir()) == [keep]:
            break
        time.sleep(.5)
    assert list(target.iterdir()) == [keep], list(target.iterdir())[:5]
    print("Uninstall preserved unrelated files")
