"""Make a transferable source kit for builders without repository access."""
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from build_unix import HERE, ROOT, digest


def main():
    source = ROOT / "release/GitGetIt-windows-x64.zip"
    if digest(source) != Path(str(source) + ".sha256").read_text().split()[0]:
        raise SystemExit("Windows release checksum mismatch")
    with ZipFile(source) as release:
        client = release.read(source.stem + "/resources/client-id").strip()
    if not re.fullmatch(rb"(Iv1\.|Iv23|Ov23)[A-Za-z0-9]{16}", client):
        raise SystemExit("Invalid public client ID")

    files = [
        "frontend/package.json", "frontend/package-lock.json", "frontend/index.html",
        "frontend/vite.config.js", "frontend/public/logo.png", "frontend/public/login_bg.jpg",
        "frontend/electron/main.cjs", "frontend/electron/preload.cjs",
        "backend/desktop.py", "backend/desktop_key.py", "packaging/requirements-linux.txt",
        "installers/worker.py", "installers/build_unix.py", "installers/linux-header.sh",
    ]
    for directory, extensions in [("backend/app", {".py"}), ("frontend/src", {".js", ".jsx", ".css"})]:
        files.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / directory).rglob("*")
                     if path.suffix in extensions and path.is_file() and not path.is_symlink())
    output = ROOT / "build/GitGetIt-native-build-kit.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as kit:
        kit.writestr("GitGetIt/client-id", client)
        kit.writestr("GitGetIt/build.sh", (HERE / "native-build.sh").read_text(encoding="utf-8"))
        for relative in sorted(files):
            kit.write(ROOT / relative, "GitGetIt/" + relative)
    with ZipFile(output) as kit:
        if kit.testzip() or any(n.endswith((".env", ".db", ".sqlite3")) for n in kit.namelist()):
            raise SystemExit("Invalid kit")
        print("Verified", len(kit.namelist()), "files in", output)


if __name__ == "__main__":
    main()
