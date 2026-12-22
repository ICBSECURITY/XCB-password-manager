import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import xcb_password_manager_final as app


class ConsultSecurityTests(unittest.TestCase):

    def setUp(self):
        self.data = [{
            "service": "GITHUB-TEST",
            "username": "usuario_prueba",
            "password": "secret-test-value"
        }]

    @patch.object(app, "list_credentials")
    @patch.object(app, "copy_password")
    @patch("builtins.input", side_effect=["1", "s"])
    def test_consult_copies_password_without_printing_it(
        self, mock_input, mock_copy, mock_list
    ):
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            app.consult_credential(self.data)

        mock_copy.assert_called_once_with("secret-test-value")
        self.assertNotIn("secret-test-value", output.getvalue())

        source = (ROOT / "src" / "xcb_password_manager_final.py").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "¿Quieres copiar la contraseña al portapapeles?",
            source
        )

    @patch.object(app, "list_credentials")
    @patch.object(app, "copy_password")
    @patch("builtins.input", side_effect=["1", "n"])
    def test_consult_does_not_copy_when_declined(
        self, mock_input, mock_copy, mock_list
    ):
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            app.consult_credential(self.data)

        mock_copy.assert_not_called()
        self.assertNotIn("secret-test-value", output.getvalue())


if __name__ == "__main__":
    unittest.main()
