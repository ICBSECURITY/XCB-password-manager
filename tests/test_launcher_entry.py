import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from updater.launcher_entry import get_data_home, main


class LauncherEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.version = "3.0.1"
        self.version_dir = self.data / "versions" / self.version
        self.updater = self.version_dir / "updater"
        self.updater.mkdir(parents=True)
        (self.updater / "__init__.py").write_text("", encoding="utf-8")
        (self.updater / "launcher.py").write_text(
            "import os\n"
            "print('XCB_TEST_LAUNCHER_OK')\n"
            "print(os.environ.get('XCB_DATA_HOME', ''))\n",
            encoding="utf-8",
        )
        self.data.mkdir(exist_ok=True)
        (self.data / "deployment.json").write_text(
            json.dumps({"current": self.version, "previous": None}),
            encoding="utf-8",
        )
        self.old = os.environ.get("XCB_DATA_HOME")
        os.environ["XCB_DATA_HOME"] = str(self.data)

    def tearDown(self):
        if self.old is None:
            os.environ.pop("XCB_DATA_HOME", None)
        else:
            os.environ["XCB_DATA_HOME"] = self.old
        self.temp.cleanup()

    def test_runs_active_version_launcher(self):
        entry_script = Path(__file__).resolve().parents[1] / "updater" / "launcher_entry.py"
        result = subprocess.run(
            [sys.executable, str(entry_script)],
            cwd=self.root,
            env={**os.environ, "XCB_DATA_HOME": str(self.data)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("XCB_TEST_LAUNCHER_OK", result.stdout)

    def test_rejects_missing_state(self):
        (self.data / "deployment.json").unlink()
        self.assertEqual(main(), 1)

    def test_rejects_invalid_version(self):
        (self.data / "deployment.json").write_text(
            '{"current":"../../bad"}', encoding="utf-8"
        )
        self.assertEqual(main(), 1)

    def test_rejects_missing_launcher(self):
        (self.updater / "launcher.py").unlink()
        self.assertEqual(main(), 1)

    def test_rejects_symlinked_launcher(self):
        target = self.root / "outside.py"
        target.write_text("print('outside')", encoding="utf-8")
        (self.updater / "launcher.py").unlink()
        (self.updater / "launcher.py").symlink_to(target)
        self.assertEqual(main(), 1)


if __name__ == "__main__":
    unittest.main()
