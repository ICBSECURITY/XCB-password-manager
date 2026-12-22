import importlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import paths


class PathsTests(unittest.TestCase):
    def reload_paths(self):
        return importlib.reload(paths)

    def test_default_user_data_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with patch.dict(os.environ, {"XCB_DATA_HOME": "", "XDG_DATA_HOME": ""}):
                with patch("pathlib.Path.home", return_value=home):
                    module = self.reload_paths()

            self.assertEqual(
                module.APP_DATA,
                home / ".local" / "share" / "xcb-password-manager",
            )

    def test_xdg_data_home_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            xdg = Path(tmp) / "custom-data"
            with patch.dict(os.environ, {"XCB_DATA_HOME": "", "XDG_DATA_HOME": str(xdg)}):
                module = self.reload_paths()

            self.assertEqual(module.APP_DATA, xdg / "xcb-password-manager")

    def test_explicit_xcb_data_home_overrides_xdg(self):
        with tempfile.TemporaryDirectory() as tmp:
            custom = Path(tmp) / "xcb-data"
            xdg = Path(tmp) / "xdg"
            with patch.dict(os.environ, {
                "XCB_DATA_HOME": str(custom),
                "XDG_DATA_HOME": str(xdg),
            }):
                module = self.reload_paths()

            self.assertEqual(module.APP_DATA, custom)
            self.assertEqual(module.VERSIONS, custom / "versions")
            self.assertEqual(module.STATE, custom / "deployment.json")
            self.assertEqual(module.PENDING, custom / "pending.json")
            self.assertEqual(module.STAGING, custom / "staging")

    def test_rejects_relative_override(self):
        with patch.dict(os.environ, {"XCB_DATA_HOME": "relative/path"}):
            with self.assertRaises(RuntimeError):
                self.reload_paths()


if __name__ == "__main__":
    unittest.main(verbosity=2)
