"""Portable build checks. Native builds also test the frozen server."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

import build_unix as build


class StandaloneTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="offline installer ")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_mac_signs_invalid_bundles_inside_out(self):
        app = self.folder / "GitGetIt.app"
        frameworks = app / "Contents/Frameworks"
        outer = frameworks / "Electron Framework.framework"
        helper = outer / "Versions/A/Helpers/Helper.app"
        reactive = frameworks / "ReactiveObjC.framework"
        valid = frameworks / "Signed.app"
        for bundle in (helper, reactive, valid):
            bundle.mkdir(parents=True)

        def verify(args, **kwargs):
            return subprocess.CompletedProcess(args, int(args[-1] != valid), stderr="missing resources")

        with patch.object(build, "run") as run, patch.object(subprocess, "run", verify):
            build.sign_mac_app(app)
        expected = []
        for bundle in (helper, outer, reactive):
            expected.append(call("codesign", "--force", "--sign", "-", bundle))
            expected.append(call("codesign", "--verify", "--verbose=2", bundle))
        expected.append(call("codesign", "--force", "--sign", "-", app))
        expected.append(call("codesign", "--verify", "--deep", "--verbose=2", app))
        self.assertEqual(run.call_args_list, expected)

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
