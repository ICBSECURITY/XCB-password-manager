import sys
import secrets
import string
import shutil
import subprocess
import json
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from premium.coin_ledger import CoinLedger, DuplicateTransaction, InsufficientCoins
from premium.coins import password_generation_reward
from premium.subscription import create_coin_subscription, create_trial
from premium.features import has_feature
from premium.welcome import grant_welcome_points

from PySide6.QtCore import Qt, QTimer, QEvent, QSettings
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFrame, QTableWidget,
    QTableWidgetItem, QInputDialog, QMessageBox, QLineEdit,
    QDialog, QFormLayout, QDialogButtonBox, QComboBox
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xcb_password_manager as core
from gui.translations import LANGUAGES, language_code, translate
from gui.notifications import NotificationCenter
from gui.login_window import LoginWindow
from updater.gui_worker import UpdateWorker
from admin.auth import AdminAuth
from admin.gui import open_admin


class CredentialDialog(QDialog):
    def __init__(self, parent=None, credential=None, language='es'):
        super().__init__(parent)
        self.language_code = language
        self.setWindowTitle(translate("Credencial", language))
        self.setMinimumWidth(390)

        layout = QFormLayout(self)
        self.service = QLineEdit()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        if credential:
            self.service.setText(credential["service"])
            self.username.setText(credential["username"])
            self.password.setText(credential["password"])

        layout.addRow(translate("Servicio", self.language_code) + ":", self.service)
        layout.addRow(translate("Usuario", self.language_code) + ":", self.username)
        layout.addRow(translate("Contraseña", self.language_code) + ":", self.password)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(translate("Guardar", self.language_code))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(translate("Cancelar", self.language_code))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self):
        return {
            "service": self.service.text().strip(),
            "username": self.username.text().strip(),
            "password": self.password.text()
        }


class MainWindow(QMainWindow):
    def __init__(self, data, master_password):
        super().__init__()
        self.notifications = NotificationCenter(self)
        self.data = data
        self.master_password = master_password
        self.is_locked = False
        self.clipboard_secret = None
        self.settings = QSettings("XCB", "PasswordManager")
        self.coins_account_id = self.settings.value("coins_account_id", "")
        if not self.coins_account_id:
            self.coins_account_id = str(uuid.uuid4())
            self.settings.setValue("coins_account_id", self.coins_account_id)
        self.coin_ledger = CoinLedger()
        self.coin_subscription_path = (
            Path.home() / ".local" / "share" /
            "xcb-password-manager" / "coin_subscription.json"
        )
        self.trial_claims_path = (
            self.coin_subscription_path.parent / "trial_claims.json"
        )

        self.update_worker = None
        self.update_timer = QTimer(self)
        self.update_timer.setInterval(6 * 60 * 60 * 1000)
        self.update_timer.timeout.connect(self.check_for_updates)
        saved_language = self.settings.value("language", "es")
        self.language_code = (
            saved_language if saved_language in LANGUAGES else "es"
        )
        self.language = LANGUAGES[self.language_code]

        self.setWindowTitle("XCB Password Manager 3.0.1")
        self.resize(1100, 720)
        self.setMinimumSize(850, 550)

        self.setStyleSheet("""
            QMainWindow, QWidget { background:#101827; color:#E5EAF2;
                font-family:Sans Serif; font-size:14px; }
            QFrame#sidebar { background:#172235;
                border-right:1px solid #29374C; }
            QLabel#logo { color:#62D6A5; font-size:21px;
                font-weight:bold; padding:18px 8px; }
            QLabel#pageTitle { font-size:26px; font-weight:bold; }
            QPushButton { background:#244A49; border:0;
                border-radius:7px; padding:11px; color:white; }
            QPushButton:hover { background:#309875; }
            QLineEdit, QComboBox, QTableWidget {
                background:#1B293D; border:1px solid #40516B;
                border-radius:6px; padding:7px; color:white;
            }
            QHeaderView::section { background:#263850; color:white;
                padding:8px; border:0; }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)

        logo = QLabel("XCB PASSWORD")
        logo.setObjectName("logo")
        side.addWidget(logo)

        self.premium_badge = QLabel()
        self.premium_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.premium_badge.setWordWrap(True)
        self.premium_badge.setStyleSheet(
            "background:#174B3B; color:#72F0B5; "
            "border:1px solid #2D9B70; border-radius:7px; "
            "padding:9px 5px; font-weight:bold; font-size:12px;"
        )
        side.addWidget(self.premium_badge)

        self.pages = QStackedWidget()
        self.buttons = []
        self.translatable = []

        sections = [
            "Inicio", "Contraseñas", "Generador", "KWallet", "Ajustes", "XCB Points"
        ]

        for index, name in enumerate(sections):
            button = QPushButton(name)
            button.setProperty("translation_key", name)
            self.translatable.append(button)
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, i=index: self.change_page(i)
            )
            side.addWidget(button)
            self.buttons.append(button)

        # Acceso administrativo local
        if AdminAuth().is_configured():
            admin_button = QPushButton('XCB Admin')
            admin_button.setStyleSheet(
                'background:#593B72; color:white; font-weight:bold;'
            )
            admin_button.clicked.connect(lambda: open_admin(self))
            side.addWidget(admin_button)
            self.admin_button = admin_button
        else:
            self.admin_button = None

        side.addStretch()
        version_label = QLabel("Versión 3.0.1")
        version_label.setProperty("translation_key", "Versión 3.0.1")
        self.translatable.append(version_label)
        side.addWidget(version_label)
        self.version_label = version_label

        root.addWidget(sidebar)
        root.addWidget(self.pages, 1)

        self.build_home()
        self.build_credentials()
        self.build_generator()
        self.build_kwallet()
        self.build_settings()
        self.build_coins()
        self.refresh_premium_badge()
        self.retranslate_ui()
        self.change_page(0)

        self.idle_label = QLabel()
        self.idle_label.setObjectName("idleCountdown")
        self.idle_label.setStyleSheet(
            "background-color: #263850; color: #FFFFFF; "
            "border: 1px solid #40516B; padding: 5px 10px; "
            "border-radius: 5px; font-weight: bold;"
        )
        self.statusBar().addPermanentWidget(self.idle_label)
        self.statusBar().show()

        self.clipboard_timer = QTimer(self)
        self.clipboard_timer.setSingleShot(True)
        self.clipboard_timer.timeout.connect(self.clear_clipboard)

        self.warning_timer = QTimer(self)
        self.warning_timer.setSingleShot(True)
        self.warning_timer.timeout.connect(self.show_idle_warning)

        self.lock_timer = QTimer(self)
        self.lock_timer.setSingleShot(True)
        self.lock_timer.timeout.connect(self.auto_lock_application)

        self.idle_remaining = 300
        self.countdown_timer = QTimer(self)
        self.countdown_timer.setInterval(1000)
        self.countdown_timer.timeout.connect(self.update_idle_countdown)

        self.panic_shortcut = QShortcut(QKeySequence("Ctrl+Shift+L"), self)
        self.panic_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.panic_shortcut.activated.connect(self.panic_lock)

        QApplication.instance().installEventFilter(self)
        self.reset_idle_timer()

        self.update_timer.start()
        QTimer.singleShot(3000, self.check_for_updates)

    def start_update_worker(self, operation):
        if self.update_worker is not None and self.update_worker.isRunning():
            return

        worker = UpdateWorker(operation, self)
        self.update_worker = worker
        worker.completed.connect(self.update_worker_completed)
        worker.failed.connect(self.update_worker_failed)
        worker.finished.connect(self.update_worker_finished)
        worker.start()

    def check_for_updates(self):
        if self.is_locked or not self.isVisible():
            return
        self.start_update_worker("check")

    def update_worker_completed(self, result):
        if not isinstance(result, dict):
            return

        if result.get("status") == "scheduled":
            self.notify_user(
                self.tr("Actualización preparada"),
                self.tr(
                    "La actualización {version} se ha verificado y "
                    "se activará al iniciar XCB."
                ).format(version=result.get("version", "")),
                8000,
            )
            return

        if not result.get("available"):
            return

        manifest = result.get("manifest", {})
        version = result.get("version", "")
        notes = manifest.get("release_notes", "").strip()

        message = self.tr(
            "Hay una nueva versión disponible: {version}"
        ).format(version=version)

        if notes:
            message += "\\n\\n" + self.tr("Novedades:") + "\\n" + notes

        message += "\\n\\n" + self.tr(
            "¿Quieres descargar y preparar esta actualización?"
        )

        dialog = QMessageBox(self)
        dialog.setWindowTitle(self.tr("Actualización disponible"))
        dialog.setText(message)
        update_button = dialog.addButton(
            self.tr("Actualizar"),
            QMessageBox.ButtonRole.AcceptRole,
        )
        dialog.addButton(
            self.tr("Más tarde"),
            QMessageBox.ButtonRole.RejectRole,
        )
        dialog.exec()

        if dialog.clickedButton() == update_button:
            self.start_update_worker("install")

    def update_worker_failed(self, message):
        QMessageBox.warning(
            self,
            self.tr("Actualización"),
            self.tr("No se pudo comprobar o preparar la actualización:")
            + "\\n" + message,
        )

    def update_worker_finished(self):
        worker = self.sender()
        if worker is self.update_worker:
            self.update_worker = None
        if worker is not None:
            worker.deleteLater()

    def add_page(self, title):
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(title)
        heading.setProperty("translation_key", title)
        self.translatable.append(heading)
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        self.pages.addWidget(page)
        return layout

    def build_home(self):
        layout = self.add_page("Inicio")
        self.home_description = QLabel()
        self.home_description.setProperty("translation_key", "HOME_DESCRIPTION")
        self.translatable.append(self.home_description)
        layout.addWidget(self.home_description)
        button = QPushButton("Bloquear aplicación")
        button.setProperty("translation_key", "Bloquear aplicación")
        self.translatable.append(button)
        button.clicked.connect(self.lock_application)
        layout.addWidget(button)
        layout.addStretch()

    def build_credentials(self):
        layout = self.add_page("Gestión de contraseñas")

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([
            translate("Servicio", self.language_code),
            translate("Usuario", self.language_code)
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        for label, callback in [
            ("Añadir", self.add_credential),
            ("Consultar", self.view_credential),
            ("Editar", self.edit_credential),
            ("Eliminar", self.delete_credential),
            ("Copiar contraseña", self.copy_credential),
            ("Actualizar", self.refresh_table),
        ]:
            button = QPushButton(label)
            button.setProperty("translation_key", label)
            self.translatable.append(button)
            button.clicked.connect(callback)
            actions.addWidget(button)

        layout.addLayout(actions)
        self.refresh_table()

    def build_generator(self):
        layout = self.add_page("Generador de contraseñas")
        self.length = QComboBox()
        self.length.addItems(["16", "20", "24", "32", "40", "60", "64"])
        self.refresh_generator_options()
        layout.addWidget(QLabel("Longitud:"))
        layout.addWidget(self.length)

        self.generated = QLineEdit()
        self.generated.setReadOnly(True)
        layout.addWidget(self.generated)

        generate = QPushButton("Generar contraseña")
        generate.setProperty("translation_key", "Generar contraseña")
        self.translatable.append(generate)
        generate.clicked.connect(self.generate_password)
        layout.addWidget(generate)

        copy = QPushButton("Copiar contraseña generada")
        copy.setProperty("translation_key", "Copiar contraseña generada")
        self.translatable.append(copy)
        copy.clicked.connect(self.copy_generated)
        layout.addWidget(copy)
        layout.addStretch()

    def build_coins(self):
        layout = self.add_page("XCB Points")

        self.coins_balance_label = QLabel()
        self.coins_balance_label.setStyleSheet(
            "font-size:24px; font-weight:bold; color:#62D6A5; padding:12px;"
        )
        layout.addWidget(self.coins_balance_label)

        self.coins_info_label = QLabel(
            "Recompensas: 20 caracteres = 100 Points | "
            "60 caracteres = 900 Points. Una recompensa diaria por longitud."
        )
        self.coins_info_label.setWordWrap(True)
        layout.addWidget(self.coins_info_label)

        self.coins_premium_label = QLabel()
        layout.addWidget(self.coins_premium_label)

        self.trial_button = QPushButton(
            "Activar prueba gratuita de Premium · 2 meses"
        )
        self.trial_button.clicked.connect(self.activate_trial)
        layout.addWidget(self.trial_button)

        actions = QHBoxLayout()
        history_button = QPushButton("Actualizar saldo e historial")
        history_button.clicked.connect(self.refresh_coins)
        actions.addWidget(history_button)

        monthly_button = QPushButton("Canjear Premium mensual · 1.000 Points")
        monthly_button.clicked.connect(lambda: self.redeem_coins("monthly"))
        actions.addWidget(monthly_button)

        yearly_button = QPushButton("Canjear Premium anual · 24.000 Points")
        yearly_button.clicked.connect(lambda: self.redeem_coins("yearly"))
        actions.addWidget(yearly_button)
        layout.addLayout(actions)

        self.premium_manage_label = QLabel()
        self.premium_manage_label.setWordWrap(True)
        layout.addWidget(self.premium_manage_label)

        self.cancel_premium_button = QPushButton(
            "Cancelar Premium al vencimiento"
        )
        self.cancel_premium_button.clicked.connect(
            self.cancel_premium_at_period_end
        )
        layout.addWidget(self.cancel_premium_button)

        change_actions = QHBoxLayout()
        monthly_change = QPushButton("Cambiar a mensual · 1.000 Points")
        monthly_change.clicked.connect(
            lambda: self.change_premium_plan("monthly")
        )
        yearly_change = QPushButton("Cambiar a anual · 24.000 Points")
        yearly_change.clicked.connect(
            lambda: self.change_premium_plan("yearly")
        )
        change_actions.addWidget(monthly_change)
        change_actions.addWidget(yearly_change)
        layout.addLayout(change_actions)

        self.coins_history = QTableWidget(0, 4)
        self.coins_history.setHorizontalHeaderLabels(
            ["Movimiento", "Cantidad", "Descripción", "Fecha UTC"]
        )
        self.coins_history.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.coins_history.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.coins_history)

        self.refresh_coins()

    def cancel_premium_at_period_end(self):
        subscription = self._load_coin_subscription()

        if not isinstance(subscription, dict):
            QMessageBox.information(self, "XCB Premium", "No hay un plan activo.")
            return

        if subscription.get("account_id") != self.coins_account_id:
            QMessageBox.warning(self, "XCB Premium", "La suscripción no pertenece a esta cuenta.")
            return

        if not self._has_active_subscription():
            QMessageBox.information(self, "XCB Premium", "Tu Premium ya ha caducado.")
            self.refresh_coins()
            return

        if subscription.get("cancel_at_period_end"):
            QMessageBox.information(
                self, "XCB Premium",
                "La cancelación al vencimiento ya está programada."
            )
            return

        answer = QMessageBox.question(
            self, "Cancelar XCB Premium",
            "¿Quieres cancelar Premium al finalizar el periodo actual?\\n\\n"
            "Conservarás todas las funciones Premium hasta la fecha de caducidad."
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        subscription["cancel_at_period_end"] = True
        try:
            self._save_coin_subscription(subscription)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.critical(self, "XCB Premium", f"No se pudo guardar: {exc}")
            return

        self.refresh_coins()
        QMessageBox.information(
            self, "XCB Premium",
            "Cancelación programada. Mantendrás Premium hasta su vencimiento."
        )

    def change_premium_plan(self, period):
        current = self._load_coin_subscription()

        if not isinstance(current, dict) or not self._has_active_subscription():
            QMessageBox.information(
                self, "XCB Premium", "No tienes una suscripción activa que cambiar."
            )
            return

        if current.get("account_id") != self.coins_account_id:
            QMessageBox.warning(self, "XCB Premium", "La suscripción no pertenece a esta cuenta.")
            return

        prices = {"monthly": 1000, "yearly": 24000}
        plans = {"monthly": "premium_monthly", "yearly": "premium_yearly"}

        if period not in prices:
            return

        if current.get("plan") == plans[period]:
            QMessageBox.information(
                self, "XCB Premium", "Ya tienes ese plan activo."
            )
            return

        price = prices[period]
        if self.coin_ledger.balance(self.coins_account_id) < price:
            QMessageBox.warning(
                self, "XCB Points",
                f"Necesitas {price:,} Points para cambiar de plan."
            )
            return

        period_label = "mensual" if period == "monthly" else "anual"
        answer = QMessageBox.question(
            self, "Cambiar plan Premium",
            f"¿Cambiar al plan {period_label}?\\n\\n"
            f"Se descontarán {price:,} Points y el nuevo periodo comenzará hoy. "
            "No se reembolsará el tiempo restante del plan anterior."
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        event_id = f"premium-plan-change:{uuid.uuid4()}"
        try:
            new_subscription = create_coin_subscription(
                self.coins_account_id, period
            )
            self.coin_ledger.redeem_premium(
                event_id, self.coins_account_id, period
            )

            try:
                self._save_coin_subscription({
                    "account_id": new_subscription.account_id,
                    "plan": new_subscription.plan,
                    "started_at": new_subscription.started_at.isoformat(),
                    "expires_at": new_subscription.expires_at.isoformat(),
                    "status": "active",
                    "auto_renew": False,
                    "provider": "xcb_coins_local",
                    "cancel_at_period_end": False,
                })
            except Exception:
                self.coin_ledger.reward(
                    f"refund:{event_id}",
                    self.coins_account_id,
                    price,
                    "Reversión: no se pudo guardar el cambio de plan",
                )
                raise

        except (InsufficientCoins, DuplicateTransaction, OSError, ValueError) as exc:
            QMessageBox.critical(
                self, "Error al cambiar el plan", str(exc)
            )
            return

        self.refresh_coins()
        QMessageBox.information(
            self, "XCB Premium",
            f"Has cambiado al plan {period_label}. "
            "El nuevo periodo ya está activo."
        )

    def refresh_premium_management(self):
        subscription = self._load_coin_subscription()

        if not isinstance(subscription, dict):
            self.premium_manage_label.setText("Gestión Premium: plan Free.")
            self.cancel_premium_button.setEnabled(False)
            return

        if subscription.get("account_id") != self.coins_account_id:
            self.premium_manage_label.setText("Gestión Premium: cuenta no coincidente.")
            self.cancel_premium_button.setEnabled(False)
            return

        if not self._has_active_subscription():
            self.premium_manage_label.setText("Gestión Premium: plan Free o suscripción caducada.")
            self.cancel_premium_button.setEnabled(False)
            return

        try:
            expiry = datetime.fromisoformat(subscription["expires_at"])
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            expiry_text = expiry.astimezone().strftime("%d/%m/%Y %H:%M")
        except (KeyError, TypeError, ValueError):
            self.premium_manage_label.setText("No se pudo leer la fecha de vencimiento.")
            self.cancel_premium_button.setEnabled(False)
            return

        if subscription.get("cancel_at_period_end"):
            self.premium_manage_label.setText(
                f"Cancelación programada. Premium seguirá activo hasta {expiry_text}."
            )
            self.cancel_premium_button.setText("Cancelación ya programada")
            self.cancel_premium_button.setEnabled(False)
        else:
            self.premium_manage_label.setText(
                f"Plan actual: {subscription.get('plan', 'Premium')} · "
                f"Vencimiento: {expiry_text}"
            )
            self.cancel_premium_button.setText("Cancelar Premium al vencimiento")
            self.cancel_premium_button.setEnabled(True)

    def refresh_coins(self):
        self.refresh_premium_badge()
        if hasattr(self, "premium_manage_label"):
            self.refresh_premium_management()
        balance = self.coin_ledger.balance(self.coins_account_id)
        self.coins_balance_label.setText(f"XCB Points: {balance:,}")

        subscription = self._load_coin_subscription()
        if subscription and subscription.get("status") == "active":
            try:
                expiry = datetime.fromisoformat(subscription["expires_at"])
                if datetime.now(timezone.utc) < expiry:
                    self.coins_premium_label.setText(
                        f"Premium activo: {subscription['plan']} · "
                        f"Caduca: {expiry.astimezone().strftime('%d/%m/%Y %H:%M')}"
                    )
                else:
                    self.coins_premium_label.setText("Premium: caducado")
            except (ValueError, KeyError, TypeError):
                self.coins_premium_label.setText("Estado Premium local no válido")
        else:
            self.coins_premium_label.setText("Plan actual: Free")

        history = self.coin_ledger.history(self.coins_account_id, limit=100)
        self.coins_history.setRowCount(len(history))
        for row, item in enumerate(history):
            amount = item["amount"]
            signed = f"+{amount}" if item["type"] == "reward" else str(amount)
            values = (
                item["type"],
                signed,
                item["description"],
                item["created_at"],
            )
            for column, value in enumerate(values):
                self.coins_history.setItem(
                    row, column, QTableWidgetItem(str(value))
                )

        if hasattr(self, "trial_button"):
            self.trial_button.setEnabled(
                not self._trial_already_claimed()
                and not self._has_active_subscription()
            )
            if self._trial_already_claimed():
                self.trial_button.setText(
                    "Prueba gratuita ya utilizada"
                )
            elif self._has_active_subscription():
                self.trial_button.setText(
                    "Ya tienes Premium activo"
                )
            else:
                self.trial_button.setText(
                    "Activar prueba gratuita de Premium · 2 meses"
                )

        if hasattr(self, "length"):
            self.refresh_generator_options()

    def _has_active_subscription(self):
        subscription = self._load_coin_subscription()
        if not isinstance(subscription, dict):
            return False
        if subscription.get("account_id") != self.coins_account_id:
            return False
        if subscription.get("status") != "active":
            return False
        try:
            expiry = datetime.fromisoformat(subscription["expires_at"])
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) < expiry.astimezone(timezone.utc)
        except (KeyError, TypeError, ValueError):
            return False

    def _trial_already_claimed(self):
        try:
            claims = json.loads(
                self.trial_claims_path.read_text(encoding="utf-8")
            )
            return self.coins_account_id in claims
        except FileNotFoundError:
            return False
        except (OSError, ValueError, TypeError):
            # Si el registro no se puede leer, no conceder otra prueba.
            return True

    def _save_trial_claim(self):
        self.trial_claims_path.parent.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )
        try:
            claims = json.loads(
                self.trial_claims_path.read_text(encoding="utf-8")
            )
            if not isinstance(claims, dict):
                raise ValueError("Registro de pruebas no válido.")
        except FileNotFoundError:
            claims = {}

        claims[self.coins_account_id] = (
            datetime.now(timezone.utc).isoformat()
        )
        temporary = self.trial_claims_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(claims, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.chmod(0o600)
        temporary.replace(self.trial_claims_path)
        self.trial_claims_path.chmod(0o600)

    def activate_trial(self):
        if self._trial_already_claimed():
            QMessageBox.information(
                self, "XCB Premium",
                "Esta cuenta ya ha utilizado su prueba gratuita."
            )
            self.refresh_coins()
            return

        if self._has_active_subscription():
            QMessageBox.information(
                self, "XCB Premium",
                "Ya tienes una suscripción Premium activa."
            )
            return

        answer = QMessageBox.question(
            self,
            "Prueba gratuita de XCB Premium",
            "¿Quieres activar Premium gratis durante 2 meses?\n\n"
            "La prueba no tiene renovación automática.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        subscription = create_trial(
            self.coins_account_id, amount=2, unit="months"
        )
        start = subscription.started_at
        expiry = subscription.expires_at

        data = {
            "account_id": subscription.account_id,
            "plan": subscription.plan,
            "started_at": start.isoformat(),
            "expires_at": expiry.isoformat(),
            "status": subscription.status,
            "auto_renew": subscription.auto_renew,
        }

        try:
            self._save_trial_claim()
            self._save_coin_subscription(data)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.critical(
                self, "XCB Premium",
                f"No se pudo guardar la prueba gratuita: {exc}"
            )
            return

        self.refresh_coins()
        QMessageBox.information(
            self,
            "XCB Premium activado",
            "Tu prueba gratuita de 2 meses está activa.\n"
            f"Caduca: {expiry.astimezone().strftime('%d/%m/%Y %H:%M')}",
        )

    def _load_coin_subscription(self):
        try:
            if not self.coin_subscription_path.exists():
                return None
            return json.loads(
                self.coin_subscription_path.read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            return None

    def _has_premium_feature(self, feature):
        subscription = self._load_coin_subscription()
        if not isinstance(subscription, dict):
            return False
        if subscription.get("account_id") != self.coins_account_id:
            return False
        if subscription.get("status") != "active":
            return False
        try:
            expiry = datetime.fromisoformat(subscription["expires_at"])
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
        except (KeyError, TypeError, ValueError):
            return False
        if datetime.now(timezone.utc) >= expiry.astimezone(timezone.utc):
            return False
        return has_feature(subscription.get("plan", "free"), feature)

    def refresh_premium_badge(self):
        """Actualiza la insignia visual según la suscripción validada."""
        subscription = self._load_coin_subscription()
        if not isinstance(subscription, dict):
            self.premium_badge.setText("FREE")
            self.premium_badge.setStyleSheet(
                "background:#263850; color:#C5D0DF; "
                "border:1px solid #40516B; border-radius:7px; "
                "padding:9px 5px; font-weight:bold; font-size:12px;"
            )
            return

        if not self._has_premium_feature("advanced_password_generator"):
            self.premium_badge.setText("FREE")
            self.premium_badge.setStyleSheet(
                "background:#263850; color:#C5D0DF; "
                "border:1px solid #40516B; border-radius:7px; "
                "padding:9px 5px; font-weight:bold; font-size:12px;"
            )
            return

        try:
            expiry = datetime.fromisoformat(subscription["expires_at"])
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            expiry_text = expiry.astimezone().strftime("%d/%m/%Y")
        except (KeyError, TypeError, ValueError):
            self.premium_badge.setText("PREMIUM ACTIVO")
            return

        plan = subscription.get("plan", "")
        label = "PREMIUM TRIAL" if plan == "premium_trial" else "PREMIUM ACTIVO"
        self.premium_badge.setText(f"{label}\\nCaduca: {expiry_text}")
        self.premium_badge.setStyleSheet(
            "background:#174B3B; color:#72F0B5; "
            "border:1px solid #2D9B70; border-radius:7px; "
            "padding:9px 5px; font-weight:bold; font-size:12px;"
        )

    def refresh_generator_options(self):
        if not hasattr(self, "length"):
            return
        previous = self.length.currentText()
        options = ["16", "20", "24", "32", "40", "60", "64"]
        if self._has_premium_feature("advanced_password_generator"):
            options.extend(["80", "100", "128", "150", "200"])
        self.length.blockSignals(True)
        self.length.clear()
        self.length.addItems(options)
        index = self.length.findText(previous)
        self.length.setCurrentIndex(index if index >= 0 else 0)
        self.length.blockSignals(False)

    def _save_coin_subscription(self, subscription):
        self.coin_subscription_path.parent.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )
        temporary = self.coin_subscription_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(subscription, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.chmod(0o600)
        temporary.replace(self.coin_subscription_path)
        self.coin_subscription_path.chmod(0o600)

    def redeem_coins(self, period):
        current = self._load_coin_subscription()
        if current and current.get("status") == "active":
            try:
                expiry = datetime.fromisoformat(current["expires_at"])
                if datetime.now(timezone.utc) < expiry:
                    QMessageBox.information(
                        self, "XCB Premium",
                        "Ya tienes una suscripción Premium activa."
                    )
                    return
            except (ValueError, KeyError, TypeError):
                pass

        prices = {"monthly": 1000, "yearly": 24000}
        if period not in prices:
            return

        price = prices[period]
        if self.coin_ledger.balance(self.coins_account_id) < price:
            QMessageBox.warning(
                self, "XCB Points",
                f"Necesitas {price:,} Points para este canje."
            )
            return

        period_label = "mensual" if period == "monthly" else "anual"
        answer = QMessageBox.question(
            self, "Confirmar canje",
            f"¿Canjear {price:,} XCB Points por Premium {period_label}?"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        event_id = f"premium-redemption:{uuid.uuid4()}"
        try:
            subscription = create_coin_subscription(
                self.coins_account_id, period
            )
            self.coin_ledger.redeem_premium(
                event_id, self.coins_account_id, period
            )
            try:
                self._save_coin_subscription({
                    "account_id": subscription.account_id,
                    "plan": subscription.plan,
                    "started_at": subscription.started_at.isoformat(),
                    "expires_at": subscription.expires_at.isoformat(),
                    "status": subscription.status,
                    "provider": "xcb_coins_local",
                })
            except Exception:
                self.coin_ledger.reward(
                    f"refund:{event_id}",
                    self.coins_account_id,
                    price,
                    "Reversión automática: no se pudo guardar Premium",
                )
                raise

            QMessageBox.information(
                self, "XCB Premium",
                f"Canje completado. Premium {period_label} activado "
                "en este dispositivo."
            )
            self.refresh_coins()
        except (InsufficientCoins, DuplicateTransaction, OSError, ValueError) as error:
            QMessageBox.critical(
                self, "Error de canje", str(error)
            )

    def build_kwallet(self):
        layout = self.add_page("KWallet")
        self.kwallet_description = QLabel()
        self.kwallet_description.setProperty("translation_key", "KWALLET_DESCRIPTION")
        self.translatable.append(self.kwallet_description)
        layout.addWidget(self.kwallet_description)
        button = QPushButton("Abrir KWalletManager")
        button.setProperty("translation_key", "Abrir KWalletManager")
        self.translatable.append(button)
        button.clicked.connect(self.open_kwallet)
        layout.addWidget(button)
        layout.addStretch()

    def build_settings(self):
        layout = self.add_page("Ajustes")
        self.language_label = QLabel()
        self.language_label.setProperty("translation_key", "Idioma de la interfaz:")
        self.translatable.append(self.language_label)
        layout.addWidget(self.language_label)
        self.language_box = QComboBox()

        for code, name in LANGUAGES.items():
            self.language_box.addItem(name, code)

        self.language_box.setCurrentIndex(
            self.language_box.findData(self.language_code)
        )
        self.language_box.currentTextChanged.connect(self.change_language)
        layout.addWidget(self.language_box)

        lock = QPushButton("Bloquear ahora")
        lock.setProperty("translation_key", "Bloquear ahora")
        self.translatable.append(lock)
        lock.clicked.connect(self.lock_application)
        layout.addWidget(lock)
        self.lock_description = QLabel()
        self.lock_description.setProperty("translation_key", "LOCK_DESCRIPTION")
        self.translatable.append(self.lock_description)
        layout.addWidget(self.lock_description)
        layout.addStretch()

    def change_page(self, index):
        self.pages.setCurrentIndex(index)
        for position, button in enumerate(self.buttons):
            button.setChecked(position == index)
        if index == 1:
            self.refresh_table()
        elif index == 5:
            self.refresh_coins()

    def refresh_table(self):
        self.table.setRowCount(len(self.data))
        for row, item in enumerate(self.data):
            self.table.setItem(
                row, 0, QTableWidgetItem(item["service"])
            )
            self.table.setItem(
                row, 1, QTableWidgetItem(item["username"])
            )

    def selected_index(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.data):
            QMessageBox.information(
                self, "Selecciona una credencial",
                self.tr("Selecciona primero una fila de la tabla.")
            )
            return None
        return row

    def notify_user(self, title, message, timeout=5500):
        """Muestra un aviso visual no modal de XCB."""
        self.statusBar().showMessage(
            f"{title}: {message}", min(timeout, 8000)
        )
        self.notifications.notify(title, message, timeout)

    def notify_coin_reward(self, amount, description):
        balance = self.coin_ledger.balance(self.coins_account_id)
        self.notify_user(
            "XCB Points",
            f"¡Has recibido +{amount} XCB Points! "
            f"Motivo: {description}. "
            f"Saldo actual: {balance:,} XCB Points.",
        )

    def award_daily_coins(self, action, amount, description):
        event_id = (
            f"action:{self.coins_account_id}:{action}:{uuid.uuid4()}"
        )
        try:
            self.coin_ledger.reward(
                event_id,
                self.coins_account_id,
                amount,
                description,
            )
            self.refresh_coins()
            self.notify_coin_reward(amount, description)
            return True
        except DuplicateTransaction:
            self.statusBar().showMessage(
                "Ya has recibido hoy la recompensa de esta acción.",
                5000,
            )
            return False
        except Exception as error:
            self.statusBar().showMessage(
                f"No se pudo registrar la recompensa: {error}", 7000
            )
            return False

    def persist(self, new_data):
        try:
            core.save_vault(new_data, self.master_password)
            self.data[:] = new_data
            self.refresh_table()
            return True
        except Exception as error:
            QMessageBox.critical(
                self, self.tr("Error de almacenamiento"),
                self.tr("No se pudo guardar la bóveda") + f": {type(error).__name__}"
            )
            return False

    def add_credential(self):
        dialog = CredentialDialog(self, language=self.language_code)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        item = dialog.values()
        if not all(item.values()):
            QMessageBox.warning(
                self, self.tr("Datos incompletos"),
                self.tr("Todos los campos son obligatorios.")
            )
            return
        new_data = [dict(entry) for entry in self.data]
        new_data.append(item)
        if self.persist(new_data):
            self.award_daily_coins(
                "credential_add", 10, "Guardar credencial"
            )
            QMessageBox.information(
                self, self.tr("Guardado"), self.tr("Credencial cifrada correctamente.")
            )
            core.save_credential_to_kwallet(
                item["service"], item["username"], item["password"]
            )

    def view_credential(self):
        index = self.selected_index()
        if index is None:
            return
        item = self.data[index]
        QMessageBox.information(
            self, item["service"],
            f"Servicio: {item['service']}\n"
            f"Usuario: {item['username']}\n"
            f"Contraseña: {item['password']}"
        )

    def edit_credential(self):
        index = self.selected_index()
        if index is None:
            return
        original = dict(self.data[index])
        dialog = CredentialDialog(self, original, self.language_code)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        item = dialog.values()
        if not all(item.values()):
            QMessageBox.warning(
                self, self.tr("Datos incompletos"),
                self.tr("Todos los campos son obligatorios.")
            )
            return
        new_data = [dict(entry) for entry in self.data]
        new_data[index] = item
        if self.persist(new_data):
            self.award_daily_coins(
                "credential_edit", 5, "Modificar credencial"
            )
            if (original["service"], original["username"]) != (
                item["service"], item["username"]
            ):
                core.remove_credential_from_kwallet(
                    original["service"], original["username"]
                )
            core.save_credential_to_kwallet(
                item["service"], item["username"], item["password"]
            )

    def delete_credential(self):
        index = self.selected_index()
        if index is None:
            return
        item = self.data[index]
        answer = QMessageBox.question(
            self, self.tr("Confirmar eliminación"),
            self.tr("¿Eliminar la credencial de {service}?").format(service=item["service"])
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        new_data = [dict(entry) for entry in self.data]
        removed = new_data.pop(index)
        if self.persist(new_data):
            self.award_daily_coins(
                "credential_delete", 5, "Eliminar credencial"
            )
            core.remove_credential_from_kwallet(
                removed["service"], removed["username"]
            )

    def copy_secret(self, secret):
        QApplication.clipboard().setText(secret)
        self.award_daily_coins(
            "copy_password", 2, "Copiar contraseña"
        )
        self.clipboard_secret = secret
        self.clipboard_timer.start(30000)
        QMessageBox.information(
            self, self.tr("Portapapeles"),
            self.tr("Contenido copiado. Se intentará limpiar en 30 segundos.")
        )

    def copy_credential(self):
        index = self.selected_index()
        if index is not None:
            self.copy_secret(self.data[index]["password"])

    def clear_clipboard(self):
        secret = self.clipboard_secret
        if not secret:
            return

        clipboard = QApplication.clipboard()

        try:
            if clipboard.text() == secret:
                clipboard.clear()

            subprocess.run(
                [
                    "qdbus6", "org.kde.klipper", "/klipper",
                    "org.kde.klipper.klipper.clearClipboardContents"
                ],
                check=True, timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )

            subprocess.run(
                [
                    "qdbus6", "org.kde.klipper", "/klipper",
                    "org.kde.klipper.klipper.clearClipboardHistory"
                ],
                check=True, timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )

            if clipboard.text() == secret:
                clipboard.clear()

            print("Limpieza del portapapeles y Klipper ejecutada.")

        except (subprocess.SubprocessError, OSError) as error:
            print(f"AVISO: No se pudo completar la limpieza: {error}")

        finally:
            self.clipboard_secret = None

    def generate_password(self):
        length = int(self.length.currentText())
        if length > 64 and not self._has_premium_feature("advanced_password_generator"):
            self.refresh_generator_options()
            QMessageBox.warning(
                self,
                "XCB Premium",
                "Esta longitud requiere XCB Premium activo. En Free, el máximo es 64 caracteres.",
            )
            return

        alphabet = string.ascii_letters + string.digits + "!@#$%&*+-_"
        password = "".join(
            secrets.choice(alphabet) for _ in range(length)
        )
        self.generated.setText(password)

        reward = password_generation_reward(length)
        if not reward:
            return

        today = datetime.now(timezone.utc).date().isoformat()
        event_id = (
            f"generator:{self.coins_account_id}:{length}:{today}"
        )

        try:
            self.coin_ledger.reward(
                event_id,
                self.coins_account_id,
                reward,
                f"Generación de contraseña de {length} caracteres",
            )
            self.refresh_coins()
            self.notify_coin_reward(
                reward,
                f"Generación de contraseña de {length} caracteres",
            )

        except DuplicateTransaction:
            self.statusBar().showMessage(
                f"La recompensa por generar {length} caracteres "
                "ya se obtuvo hoy.",
                6000,
            )

        except Exception as error:
            self.statusBar().showMessage(
                f"Error al registrar XCB Points: {error}",
                10000,
            )

    def copy_generated(self):
        if self.generated.text():
            self.copy_secret(self.generated.text())

    def open_kwallet(self):
        executable = (
            shutil.which("kwalletmanager6")
            or shutil.which("kwalletmanager5")
            or shutil.which("kwalletmanager")
        )
        if not executable:
            QMessageBox.warning(
                self, "KWalletManager",
                self.tr("No se encuentra KWalletManager instalado.")
            )
            return
        try:
            subprocess.Popen(
                [executable],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
        except OSError as error:
            QMessageBox.warning(self, "KWallet", str(error))

    def change_language(self, language):
        code = language_code(language)
        self.language_code = code
        self.language = LANGUAGES[code]
        self.settings.setValue("language", code)
        self.retranslate_ui()

    def tr(self, text):
        return translate(text, self.language_code)

    def retranslate_ui(self):
        self.setWindowTitle(
            self.tr("XCB Password Manager 3.0.1")
        )

        for widget in self.translatable:
            key = widget.property("translation_key")
            if key:
                widget.setText(self.tr(key))

        self.table.setHorizontalHeaderLabels([
            self.tr("Servicio"),
            self.tr("Usuario")
        ])

        self.language_box.blockSignals(True)
        self.language_box.setCurrentIndex(
            self.language_box.findData(self.language_code)
        )
        self.language_box.blockSignals(False)

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "countdown_timer"):
            self.reset_idle_timer()

    def eventFilter(self, watched, event):
        if self.is_locked:
            return False

        if event.type() in (
            QEvent.Type.KeyPress,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseMove,
            QEvent.Type.Wheel,
        ):
            self.reset_idle_timer()
        return False

    def reset_idle_timer(self):
        if self.is_locked or not self.isVisible():
            return
        self.warning_timer.start(270000)
        self.lock_timer.start(300000)
        self.idle_remaining = 300
        self.update_idle_countdown()
        self.countdown_timer.start()

    def update_idle_countdown(self):
        minutes, seconds = divmod(max(0, self.idle_remaining), 60)
        remaining = f"{minutes:02d}:{seconds:02d}"
        self.idle_label.setText(
            self.tr("Bloqueo automático en: {time}").format(time=remaining)
        )

        if self.idle_remaining <= 30:
            self.idle_label.setStyleSheet(
                "background-color: #991B1B; color: #FFFFFF; "
                "border: 2px solid #EF4444; padding: 5px 10px; "
                "border-radius: 5px; font-weight: bold;"
            )
        else:
            self.idle_label.setStyleSheet(
                "background-color: #263850; color: #FFFFFF; "
                "border: 1px solid #40516B; padding: 5px 10px; "
                "border-radius: 5px; font-weight: bold;"
            )

        if self.idle_remaining > 0:
            self.idle_remaining -= 1
        else:
            self.countdown_timer.stop()

    def show_idle_warning(self):
        self.idle_label.setStyleSheet(
            "background-color: #991B1B; color: #FFFFFF; "
            "border: 2px solid #EF4444; padding: 5px 10px; "
            "border-radius: 5px; font-weight: bold;"
        )
        QMessageBox.warning(
            self, self.tr("Aviso de seguridad"),
            self.tr("La sesión se bloqueará en 30 segundos si no hay actividad.")
        )

    def panic_lock(self):
        """Bloqueo de emergencia exclusivo de XCB Premium."""
        if self.is_locked:
            return
        if not self._has_premium_feature("xcb_panic_lock"):
            self.statusBar().showMessage(
                "XCB Panic Lock requiere una suscripción Premium activa.",
                6000,
            )
            return
        self.lock_application()

    def auto_lock_application(self):
        # Mostrar cero antes de abrir el diálogo de desbloqueo.
        self.idle_remaining = 0
        self.update_idle_countdown()
        self.countdown_timer.stop()
        self.idle_label.repaint()
        QApplication.processEvents()
        self.lock_application()

    def lock_application(self):
        self.is_locked = True
        self.warning_timer.stop()
        self.lock_timer.stop()
        self.countdown_timer.stop()
        self.clipboard_timer.stop()
        self.clear_clipboard()

        while True:
            password, accepted = QInputDialog.getText(
                self, self.tr("XCB bloqueado"),
                self.tr("Introduce la contraseña maestra para desbloquear:"),
                QLineEdit.EchoMode.Password
            )
            if not accepted:
                self.close()
                return
            try:
                restored = core.load_vault(password)
                self.data[:] = restored
                self.master_password = password
                self.refresh_table()
                self.is_locked = False
                break
            except Exception:
                QMessageBox.warning(
                    self, self.tr("Acceso denegado"),
                    self.tr("La contraseña maestra no es válida.")
                )
        self.reset_idle_timer()

    def closeEvent(self, event):
        self.update_timer.stop()
        if self.update_worker is not None and self.update_worker.isRunning():
            QMessageBox.information(
                self,
                self.tr("Actualización en curso"),
                self.tr(
                    "Espera a que termine la operación de actualización "
                    "antes de cerrar XCB."
                ),
            )
            event.ignore()
            return
        self.warning_timer.stop()
        self.lock_timer.stop()
        self.countdown_timer.stop()
        self.clipboard_timer.stop()
        self.clear_clipboard()
        self.master_password = None
        self.data.clear()
        event.accept()


    def award_welcome_points(self):
        if not getattr(self, "_welcome_points_pending", False):
            return

        try:
            granted = grant_welcome_points(
                self.coin_ledger,
                self.coins_account_id,
            )
            self.refresh_coins()

            if granted:
                self.notify_user(
                    "¡Bienvenido a XCB!",
                    "Has recibido 24.000 XCB Points de bienvenida.",
                    8000,
                )
            else:
                self.statusBar().showMessage(
                    "La recompensa de bienvenida ya estaba registrada.",
                    6000,
                )

        except Exception as error:
            QMessageBox.warning(
                self,
                "Recompensa de bienvenida",
                f"No se pudieron registrar los Points: {error}",
            )


def main():
    app = QApplication(sys.argv)
    login = LoginWindow()
    if login.exec() != QDialog.DialogCode.Accepted:
        return 0

    window = MainWindow(login.data, login.master_password)
    window._welcome_points_pending = login.created_new_vault
    window.show()
    QTimer.singleShot(500, window.award_welcome_points)
    from updater.startup import confirm_startup
    def confirm_update_startup():
        if confirm_startup():
            window.notify_user(
                "XCB Password Manager",
                "La actualización se ha activado y el arranque "
                "se ha confirmado correctamente.",
                8000,
            )

    QTimer.singleShot(10000, confirm_update_startup)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
