import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import xcb_password_manager_final as app


class CredentialEditTests(unittest.TestCase):

    def setUp(self):
        self.data = [{
            "service": "GITHUB-TEST",
            "username": "usuario_prueba",
            "password": "old-test-password"
        }]

    @patch.object(app, "save_credential_to_kwallet", return_value=True)
    @patch.object(app, "save_vault")
    @patch.object(app, "list_credentials")
    @patch("getpass.getpass", side_effect=[
        "new-test-password",
        "new-test-password"
    ])
    @patch("builtins.input", return_value="1")
    def test_edit_changes_password_and_saves_vault(
        self, mock_input, mock_getpass, mock_list,
        mock_save, mock_kwallet
    ):
        app.edit_credential(self.data, "master-test")

        self.assertEqual(
            self.data[0]["password"],
            "new-test-password"
        )
        mock_save.assert_called_once()
        mock_kwallet.assert_called_once_with(
            "GITHUB-TEST",
            "usuario_prueba",
            "new-test-password"
        )

    @patch.object(app, "save_credential_to_kwallet", return_value=True)
    @patch.object(app, "save_vault")
    @patch.object(app, "list_credentials")
    @patch("getpass.getpass", side_effect=[
        "new-test-password",
        "different-test-password"
    ])
    @patch("builtins.input", return_value="1")
    def test_edit_rejects_non_matching_passwords(
        self, mock_input, mock_getpass, mock_list,
        mock_save, mock_kwallet
    ):
        original = self.data[0]["password"]

        app.edit_credential(self.data, "master-test")

        self.assertEqual(self.data[0]["password"], original)
        mock_save.assert_not_called()
        mock_kwallet.assert_not_called()


if __name__ == "__main__":
    unittest.main()
