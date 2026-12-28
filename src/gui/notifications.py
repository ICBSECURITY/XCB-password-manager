"""Centro de notificaciones visuales multiplataforma de XCB."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class NotificationCenter:
    def __init__(self, parent):
        self.parent = parent
        self._toast = None

    def notify(self, title, message, timeout=5500):
        if self._toast is not None:
            self._toast.close()
            self._toast.deleteLater()
            self._toast = None

        toast = QFrame(self.parent)
        toast.setObjectName("xcbNotification")
        toast.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        toast.setFixedWidth(360)
        toast.setStyleSheet("""
            QFrame#xcbNotification {
                background-color: #20334A;
                border: 1px solid #62D6A5;
                border-radius: 10px;
            }
            QLabel#xcbNotificationTitle {
                color: #62D6A5;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QLabel#xcbNotificationMessage {
                color: #F1F5F9;
                font-size: 13px;
                border: none;
            }
        """)

        layout = QVBoxLayout(toast)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(5)

        heading = QLabel(str(title), toast)
        heading.setObjectName("xcbNotificationTitle")
        heading.setWordWrap(True)

        body = QLabel(str(message), toast)
        body.setObjectName("xcbNotificationMessage")
        body.setWordWrap(True)

        layout.addWidget(heading)
        layout.addWidget(body)

        toast.adjustSize()
        toast.move(
            max(12, self.parent.width() - toast.width() - 20),
            max(12, self.parent.height() - toast.height() - 48),
        )

        self._toast = toast
        toast.show()
        toast.raise_()

        timer = QTimer(toast)
        timer.setSingleShot(True)

        def dismiss():
            toast.close()
            toast.deleteLater()
            if self._toast is toast:
                self._toast = None

        timer.timeout.connect(dismiss)
        timer.start(max(1500, int(timeout)))
