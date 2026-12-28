import tempfile
import unittest
from pathlib import Path

from updater.platform_paths import (
    get_data_home,
    get_launcher_directory,
    PlatformPathError,
)


class PlatformPathsTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_linux_default(self):
        self.assertEqual(
            get_data_home("linux", {}, self.home),
            self.home / ".local/share/xcb-password-manager",
        )

    def test_linux_xdg(self):
        xdg = self.home / "xdg"
        self.assertEqual(
            get_data_home("linux", {"XDG_DATA_HOME": str(xdg)}, self.home),
            xdg / "xcb-password-manager",
        )

    def test_windows_default(self):
        self.assertEqual(
            get_data_home("win32", {}, self.home),
            self.home / "AppData/Local/XCB/Password Manager",
        )

    def test_windows_localappdata(self):
        local = self.home / "LocalAppData"
        self.assertEqual(
            get_data_home("win32", {"LOCALAPPDATA": str(local)}, self.home),
            local / "XCB/Password Manager",
        )

    def test_macos_default(self):
        self.assertEqual(
            get_data_home("darwin", {}, self.home),
            self.home / "Library/Application Support/XCB Password Manager",
        )

    def test_xcb_override_has_priority(self):
        custom = self.home / "custom"
        self.assertEqual(
            get_data_home(
                "win32",
                {"XCB_DATA_HOME": str(custom), "LOCALAPPDATA": str(self.home)},
                self.home,
            ),
            custom,
        )

    def test_rejects_relative_override(self):
        with self.assertRaises(PlatformPathError):
            get_data_home("linux", {"XCB_DATA_HOME": "relative"}, self.home)

    def test_rejects_relative_xdg(self):
        with self.assertRaises(PlatformPathError):
            get_data_home("linux", {"XDG_DATA_HOME": "relative"}, self.home)

    def test_windows_launcher_directory(self):
        local = self.home / "LocalAppData"
        self.assertEqual(
            get_launcher_directory("win32", {"LOCALAPPDATA": str(local)}, self.home),
            local / "Programs/XCB",
        )

    def test_macos_launcher_directory(self):
        self.assertEqual(
            get_launcher_directory("darwin", {}, self.home),
            self.home / "Applications",
        )

    def test_linux_launcher_directory(self):
        self.assertEqual(
            get_launcher_directory("linux", {}, self.home),
            self.home / ".local/bin",
        )

    def test_rejects_unknown_system(self):
        with self.assertRaises(PlatformPathError):
            get_data_home("freebsd", {}, self.home)


if __name__ == "__main__":
    unittest.main(verbosity=2)
