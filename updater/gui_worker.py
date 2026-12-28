from PySide6.QtCore import QThread, Signal

from updater.github_releases import check_github_release
from updater.update_installer import update_from_github


class UpdateWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, operation="check", parent=None):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            if self.operation == "check":
                result = check_github_release()
            elif self.operation == "install":
                result = update_from_github()
            else:
                raise ValueError("Operación de actualización desconocida.")

            self.completed.emit(result)
        except Exception as error:
            self.failed.emit(str(error))
