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


def save_state(data):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=".deployment-", dir=STATE.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, STATE)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_state():
    if not STATE.exists():
        return {"current": None, "previous": None}
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (ValueError, OSError) as error:
        raise DeploymentError("Estado de instalación no válido.") from error


def activate_version(version):
    if not valid_version(version):
        raise DeploymentError("Versión no válida.")

    VERSIONS.mkdir(parents=True, exist_ok=True)
    candidate = VERSIONS / version

    if candidate.is_symlink() or not candidate.is_dir():
        raise DeploymentError("La versión preparada no existe o no es segura.")

    if not any(candidate.iterdir()):
        raise DeploymentError("La carpeta de versión está vacía.")

    state = read_state()
    if state.get("current") == version:
        raise DeploymentError("Esa versión ya está activada.")

    save_state({
        "current": version,
        "previous": state.get("current"),
    })
    return state.get("current")


def rollback():
    state = read_state()
    previous = state.get("previous")

    if not valid_version(previous):
        raise DeploymentError("No hay una versión anterior para restaurar.")

    candidate = VERSIONS / previous
    if candidate.is_symlink() or not candidate.is_dir() or not any(candidate.iterdir()):
        raise DeploymentError("La versión anterior no está disponible.")

    save_state({
        "current": previous,
        "previous": state.get("current"),
    })
    return previous
