"""Portable build checks. Native builds also test the frozen server."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import build_unix as build


class StandaloneTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="offline installer ")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_linux_checksum_and_corruption(self):
        shell = shutil.which("sh") or r"C:\Program Files\Git\bin\bash.exe"
        app = self.folder / "app"
        app.mkdir()
        (app / "gitgetit").touch()
        installer = self.folder / "setup.sh"
        build.linux_installer(app, installer)
        command = [shell, "setup.sh", "--verify"]
        subprocess.run(command, cwd=self.folder, check=True)
        with installer.open("ab") as stream:
            stream.write(b"!")
        bad = subprocess.run(command, cwd=self.folder, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(b"checksum mismatch", bad.stderr)

    def test_worker_from_source(self):
        resources = self.folder / "resources"
        resources.mkdir()
        build.install_app(resources, "test-client")
        backend = resources / "backend"
        backend.mkdir()
        self.assertFalse((resources / "app/.env").exists())
        original = subprocess.Popen

        def source_worker(args, **kwargs):
            self.assertEqual(args[0], backend / "gitgetit-worker")
            kwargs["env"]["PYTHONPATH"] = str(build.ROOT / "backend")
            return original([sys.executable, "-B", build.HERE / "worker.py", *args[1:]], **kwargs)

        with patch.object(subprocess, "Popen", source_worker):
            build.smoke_test(resources, self.folder)


if __name__ == "__main__":
    unittest.main()
