import os
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox
)
from PySide6.QtCore import Qt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import xcb_password_manager as core
from cryptography.exceptions import InvalidTag


class LoginWindow(QDialog):
    def __init__(self):
        super().__init__()

        test_vault = os.environ.get("XCB_VAULT_PATH")
        if test_vault:
            core.VAULT = Path(test_vault).expanduser()

        self.data = None
        self.master_password = None
        self.created_new_vault = False

        self.setWindowTitle("XCB Password Manager — Acceso")
        self.setFixedSize(460, 360)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.WindowCloseButtonHint
        )

        self.setStyleSheet("""
            QDialog {
                background: #101827;
                color: #E5EAF2;
            }
            QLabel {
                color: #E5EAF2;
                font-size: 14px;
            }
            QLabel#heading {
                color: #62D6A5;
                font-size: 25px;
                font-weight: bold;
            }
            QLineEdit {
                background: #1B293D;
                border: 1px solid #40516B;
                border-radius: 7px;
                padding: 12px;
                color: white;
                font-size: 15px;
            }
            QPushButton {
                background: #247B61;
                border: none;
                border-radius: 7px;
                padding: 12px;
                color: white;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #309875;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(17)

        heading = QLabel("XCB PASSWORD")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)

        self.password = QLineEdit()
        self.password.setPlaceholderText("Contraseña maestra")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.returnPressed.connect(self.authenticate)
        layout.addWidget(self.password)

        self.confirmation = QLineEdit()
        self.confirmation.setPlaceholderText("Confirmar contraseña maestra")
        self.confirmation.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirmation.returnPressed.connect(self.authenticate)
        layout.addWidget(self.confirmation)

        self.confirmation.hide()

        self.submit_button = QPushButton("Desbloquear bóveda")
        self.submit_button.clicked.connect(self.authenticate)
        layout.addWidget(self.submit_button)

        self.password.setFocus()
        self.refresh_status()

    def refresh_status(self):
        if core.VAULT.exists():
            self.status.setText("Introduce tu contraseña para desbloquear")
            self.confirmation.hide()
            self.submit_button.setText("Desbloquear bóveda")
        else:
            self.status.setText("No existe una bóveda. Crea una nueva.")
            self.confirmation.show()
            self.submit_button.setText("Crear bóveda cifrada")

    def authenticate(self):
        password = self.password.text()

        if not password:
            QMessageBox.warning(
                self, "Contraseña necesaria",
                "Introduce la contraseña maestra."
            )
            return

        if not core.VAULT.exists():
            confirmation = self.confirmation.text()

            if len(password) < 14:
                QMessageBox.warning(
                    self, "Contraseña demasiado corta",
                    "La contraseña maestra debe tener al menos 14 caracteres."
                )
                return

            if password != confirmation:
                QMessageBox.warning(
                    self, "No coincide",
                    "Las contraseñas no coinciden."
                )
                self.confirmation.clear()
                return

            try:
                core.save_vault([], password)
                self.data = []
                self.master_password = password
                self.created_new_vault = True
                self.accept()
            except Exception as error:
                QMessageBox.critical(
                    self, "Error al crear la bóveda", str(error)
                )
            return

        try:
            self.data = core.load_vault(password)
            self.master_password = password
            self.accept()

        except InvalidTag:
            self.password.clear()
            QMessageBox.warning(
                self, "Acceso denegado",
                "La contraseña maestra es incorrecta."
            )

        except Exception as error:
            QMessageBox.critical(
                self, "Error al abrir la bóveda", str(error)
            )
