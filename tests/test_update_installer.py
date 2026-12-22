import unittest
from unittest.mock import patch

from updater.update_installer import update_from_github


class UpdateInstallerTests(unittest.TestCase):
    @patch("updater.update_installer.fetch_bytes")
    @patch("updater.update_installer.verify_manifest")
    @patch("updater.update_installer.download_update")
    @patch("updater.update_installer.install_verified_package")
    def test_schedules_verified_update(self, install, download, verify, fetch):
        fetch.side_effect = [b'{"manifest":true}', b"signature"]
        verify.return_value = {
            "version": "3.1.0",
            "platform": "parrot-linux",
        }
        download.return_value = "/tmp/package.tar.gz"
        install.return_value = {"version": "3.1.0"}
        with patch("updater.update_installer.repository", return_value="owner/repo"), \
             patch("updater.update_installer.release_urls", return_value=("https://example.test/m", "https://example.test/s")), \
             patch("updater.client.CURRENT_PLATFORM", "parrot-linux"), \
             patch("updater.client.CURRENT_VERSION", "3.0.0"):
            result = update_from_github("owner/repo")
        self.assertEqual(result["status"], "scheduled")
        self.assertEqual(result["version"], "3.1.0")
        install.assert_called_once()

    @patch("updater.update_installer.fetch_bytes")
    @patch("updater.update_installer.verify_manifest")
    def test_rejects_wrong_platform(self, verify, fetch):
        fetch.side_effect = [b"manifest", b"signature"]
        verify.return_value = {"version": "3.1.0", "platform": "mint-linux"}
        with patch("updater.update_installer.release_urls", return_value=("https://example.test/m", "https://example.test/s")), \
             patch("updater.client.CURRENT_PLATFORM", "parrot-linux"):
            with self.assertRaises(Exception):
                update_from_github("owner/repo")

if __name__ == "__main__":
    unittest.main()
