import tempfile
import unittest
from pathlib import Path

from updater.platforms import detect_platform, PlatformError


class PlatformTests(unittest.TestCase):
    def detect(self, content):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "os-release"
            path.write_text(content, encoding="utf-8")
            return detect_platform(path)

    def test_detects_parrot(self):
        self.assertEqual(
            self.detect('ID=parrot\nNAME="Parrot OS"\n'),
            "parrot-linux",
        )

    def test_detects_linux_mint(self):
        self.assertEqual(
            self.detect('ID=linuxmint\nID_LIKE="ubuntu debian"\n'),
            "mint-linux",
        )

    def test_rejects_unsupported_distribution(self):
        with self.assertRaises(PlatformError):
            self.detect('ID=fedora\n')

    def test_rejects_missing_file(self):
        with self.assertRaises(PlatformError):
            detect_platform("/ruta/inexistente/os-release")


if __name__ == "__main__":
    unittest.main()
