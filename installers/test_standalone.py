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

    def test_mac_busy_then_success(self):
        output = self.folder / "GitGetIt-macos-arm64.dmg"
        source = self.folder / "image"
        attempts = []

        def create(args, **kwargs):
            candidate = args[-1]
            self.assertFalse(candidate.exists())
            attempts.append(candidate)
            if len(attempts) == 1:
                candidate.write_bytes(b"partial")
                return subprocess.CompletedProcess(args, 1, "hdiutil: create failed - Resource busy\n")
            candidate.write_bytes(b"complete")
            return subprocess.CompletedProcess(args, 0, "created\n")

        with patch.object(subprocess, "run", create), patch.object(build, "run") as verify, \
                patch.object(build.time, "sleep") as sleep:
            build.create_dmg(source, output)
        sleep.assert_called_once_with(2)
        verify.assert_called_once_with("hdiutil", "verify", attempts[1])
        self.assertEqual(output.read_bytes(), b"complete")

    def test_mac_create_failure_limits(self):
        for reason, count in [("Resource busy", 5), ("Permission denied", 1)]:
            with self.subTest(reason=reason), patch.object(build.time, "sleep") as sleep, \
                    patch.object(subprocess, "run") as create:
                create.return_value = subprocess.CompletedProcess(["hdiutil"], 1, reason)
                with self.assertRaises(subprocess.CalledProcessError):
                    build.create_dmg(self.folder / "image", self.folder / "output.dmg")
                self.assertEqual(create.call_count, count)
                self.assertEqual(sleep.call_count, count - 1)

    def test_mac_rejects_unverified_image(self):
        output = self.folder / "output.dmg"
        with patch.object(subprocess, "run") as create, patch.object(build, "run") as verify:
            create.return_value = subprocess.CompletedProcess(["hdiutil"], 0, "created")
            verify.side_effect = subprocess.CalledProcessError(1, ["hdiutil", "verify"])
            with self.assertRaises(subprocess.CalledProcessError):
                build.create_dmg(self.folder / "image", output)
        self.assertFalse(output.exists())
        create.assert_called_once()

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
