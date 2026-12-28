import tempfile
import unittest
from pathlib import Path

from updater.platform_info import (
    detect_platform,
    PlatformInfoError,
)


class PlatformInfoTests(unittest.TestCase):

    def test_detects_windows_x64(self):
        self.assertEqual(
            detect_platform(system="win32", machine="AMD64"),
            "windows-x86_64",
        )

    def test_detects_windows_arm64(self):
        self.assertEqual(
            detect_platform(system="win32", machine="ARM64"),
            "windows-arm64",
        )

    def test_detects_macos_intel(self):
        self.assertEqual(
            detect_platform(system="darwin", machine="x86_64"),
            "macos-x86_64",
        )

    def test_detects_macos_apple_silicon(self):
        self.assertEqual(
            detect_platform(system="darwin", machine="arm64"),
            "macos-arm64",
        )

    def test_detects_parrot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "os-release"
            path.write_text("ID=parrot\n", encoding="utf-8")
            self.assertEqual(
                detect_platform("linux", "x86_64", path),
                "parrot-linux",
            )

    def test_detects_linux_mint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "os-release"
            path.write_text(
                'ID=linuxmint\nID_LIKE="ubuntu debian"\n',
                encoding="utf-8",
            )
            self.assertEqual(
                detect_platform("linux", "x86_64", path),
                "mint-linux",
            )

    def test_detects_other_linux(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "os-release"
            path.write_text("ID=fedora\n", encoding="utf-8")
            self.assertEqual(
                detect_platform("linux", "x86_64", path),
                "linux-x86_64",
            )

    def test_detects_linux_arm64(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "os-release"
            path.write_text("ID=debian\n", encoding="utf-8")
            self.assertEqual(
                detect_platform("linux", "aarch64", path),
                "linux-arm64",
            )

    def test_rejects_unknown_architecture(self):
        with self.assertRaises(PlatformInfoError):
            detect_platform("linux", "mips")

    def test_rejects_unknown_system(self):
        with self.assertRaises(PlatformInfoError):
            detect_platform("freebsd", "x86_64")

    def test_rejects_missing_linux_release_file(self):
        with self.assertRaises(PlatformInfoError):
            detect_platform(
                "linux",
                "x86_64",
                "/ruta/inexistente/os-release",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
