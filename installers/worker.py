"""Single PyInstaller executable for the desktop server and native key prompt."""
import multiprocessing
import sys
import tempfile
from pathlib import Path


def main():
    multiprocessing.freeze_support()
    if sys.argv[1:2] == ["--key"]:
        del sys.argv[1]
        from desktop_key import main as run
    elif sys.argv[1:2] == ["--check"]:
        import tkinter
        import desktop
        import desktop_key
        from app.auth.credentials import backend

        backend()
        print("Tcl", tkinter.Tcl().eval("info patchlevel"))
        return
    elif sys.argv[1:2] == ["--test-desktop"]:
        from app.database import session
        from desktop import main as serve

        sys.argv[1] = "--desktop"
        with tempfile.TemporaryDirectory() as folder:
            session.default_path = lambda: Path(folder) / "smoke.sqlite3"
            serve()
        return
    else:
        from desktop import main as run
    run()


if __name__ == "__main__":
    main()
