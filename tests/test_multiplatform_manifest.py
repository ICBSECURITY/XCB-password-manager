import unittest

from updater.verifier import ALLOWED_PLATFORMS


class MultiplatformManifestTests(unittest.TestCase):

    def test_all_target_platforms_are_allowed(self):
        expected = {
            "parrot-linux",
            "mint-linux",
            "linux-x86_64",
            "linux-arm64",
            "windows-x86_64",
            "windows-arm64",
            "macos-x86_64",
            "macos-arm64",
        }
        self.assertEqual(ALLOWED_PLATFORMS, expected)

    def test_legacy_linux_platforms_are_preserved(self):
        self.assertIn("parrot-linux", ALLOWED_PLATFORMS)
        self.assertIn("mint-linux", ALLOWED_PLATFORMS)

    def test_windows_targets_are_registered(self):
        self.assertIn("windows-x86_64", ALLOWED_PLATFORMS)
        self.assertIn("windows-arm64", ALLOWED_PLATFORMS)

    def test_macos_targets_are_registered(self):
        self.assertIn("macos-x86_64", ALLOWED_PLATFORMS)
        self.assertIn("macos-arm64", ALLOWED_PLATFORMS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
