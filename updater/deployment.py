import json
import os
import re
import tempfile
from pathlib import Path

from updater.paths import VERSIONS, STATE


class DeploymentError(Exception):
    pass


def valid_version(version):
    return isinstance(version, str) and bool(
        re.fullmatch(r"\d+\.\d+\.\d+", version)
    )


def _validate_version_directory(version):
    if not valid_version(version):
        raise DeploymentError("Versión no válida.")

    candidate = VERSIONS / version

    if candidate.is_symlink() or not candidate.is_dir():
        raise DeploymentError("La versión preparada no existe o no es segura.")

    app_dir = candidate / "app"
    entrypoint = app_dir / "main.py"

    if app_dir.is_symlink() or not app_dir.is_dir():
        raise DeploymentError("El directorio app no es válido o es un enlace simbólico.")

    if entrypoint.is_symlink() or not entrypoint.is_file():
        raise DeploymentError("La versión no contiene app/main.py válido.")

    return candidate


def save_state(data):
    STATE.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=".deployment-", dir=STATE.parent
    )

    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)

        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, STATE)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_state():
    if STATE.is_symlink():
        raise DeploymentError("El estado de instalación no puede ser un enlace simbólico.")

    if not STATE.exists():
        return {"current": None, "previous": None}

    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            raise ValueError

        current = data.get("current")
        previous = data.get("previous")

        if current is not None and not valid_version(current):
            raise ValueError

        if previous is not None and not valid_version(previous):
            raise ValueError

        return {"current": current, "previous": previous}

    except (ValueError, OSError, TypeError) as error:
        raise DeploymentError("Estado de instalación no válido.") from error


def activate_version(version):
    VERSIONS.mkdir(parents=True, exist_ok=True)
    _validate_version_directory(version)

    state = read_state()

    if state["current"] == version:
        raise DeploymentError("Esa versión ya está activada.")

    save_state({
        "current": version,
        "previous": state["current"],
    })

    return state["current"]


def rollback():
    state = read_state()
    previous = state["previous"]

    if not valid_version(previous):
        raise DeploymentError("No hay una versión anterior para restaurar.")

    _validate_version_directory(previous)

    save_state({
        "current": previous,
        "previous": state["current"],
    })

    return previous
