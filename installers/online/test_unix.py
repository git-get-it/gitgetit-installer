"""Exercise Unix installer file handling with stubbed native tools on any host."""
import hashlib
import os
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch

import unix_setup as setup


class InstallTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="GitGetIt unix test ")
        self.addCleanup(work.cleanup)
        self.user = Path(work.name)
        self.data = self.user / "custom data"
        self.command = self.user / ".local/bin/gitgetit"
        self.enterContext(patch.object(Path, "home", return_value=self.user))
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(self.data)))
        self.enterContext(patch.object(os, "getuid", return_value=1000, create=True))
        self.enterContext(patch.object(setup.sys, "argv", ["python", "installer"]))
        self.enterContext(patch.object(setup, "unpack", self.payload))

    def payload(self, options, folder):
        root = folder / "payload"
        for name, data in [
            ("launch.sh", "#!/bin/sh\n"),
            ("resources/app/package.json", '{"version":"1.0.0"}'),
            ("resources/backend/requirements-linux.txt", "keyring\nSecretStorage>=3.3\n"),
        ]:
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(data)
        return root

    @patch("platform.machine", return_value="x86_64")
    @patch("platform.system", return_value="Linux")
    def test_linux_reinstall_and_conflict(self, *_):
        target = self.data / "opt/gitgetit"
        target.mkdir(parents=True)
        with self.assertRaises(SystemExit):
            setup.main({"system": "Linux"})
        target.rmdir()
        for _ in range(2):
            setup.main({"system": "Linux"})
            self.assertTrue((target / "launch.sh").is_file())
            self.assertIn(str(target / "launch.sh"), self.command.read_text())
            menu = self.data / "applications/gitgetit.desktop"
            self.assertIn('Exec="', menu.read_text())
            self.assertIn("logo.png", menu.read_text())

    def native(self, args, check):
        self.assertTrue(check)
        if args[0] == "/usr/bin/curl":
            Path(args[-2]).write_bytes(b"runtime")
        if args[0] == "/usr/bin/ditto":
            contents = args[-1] / "Electron.app/Contents"
            (contents / "Resources").mkdir(parents=True)
            (contents / "Info.plist").write_bytes(plistlib.dumps({}))
        if "pip" in args:
            self.assertNotIn("SecretStorage>=3.3", args)
            self.assertIn("keyring", args)

    @patch("platform.machine", return_value="arm64")
    @patch("platform.system", return_value="Darwin")
    def test_mac_runtime_and_bundle(self, *_):
        options = {"system": "Darwin", "runtime": {"arm64": ("fixture", "wrong")}}
        with patch.object(setup.subprocess, "run", self.native):
            with self.assertRaisesRegex(SystemExit, "checksum"):
                setup.main(options)
            options["runtime"]["arm64"] = ("fixture", hashlib.sha256(b"runtime").hexdigest())
            setup.main(options)
        contents = self.user / "Applications/GitGetIt.app/Contents"
        meta = plistlib.loads((contents / "Info.plist").read_bytes())
        self.assertEqual(meta["CFBundleName"], "GitGetIt")
        self.assertIn("GITGETIT_PYTHON", (contents / "Resources/app/mac.cjs").read_text())
        self.assertIn("exec open", self.command.read_text())


if __name__ == "__main__":
    unittest.main()
