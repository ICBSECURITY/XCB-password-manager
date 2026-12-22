import json
import os
import tempfile

from updater.deployment import (
    VERSIONS,
    STATE,
    DeploymentError,
    activate_version,
    valid_version,
)

PENDING = STATE.parent / "pending.json"


def _atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".xcb-pending-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def schedule_activation(version):
    if not valid_version(version):
        raise DeploymentError("Versión no válida.")

    candidate = VERSIONS / version
    if candidate.is_symlink() or not candidate.is_dir():
        raise DeploymentError("La versión preparada no está disponible.")

    if not any(candidate.iterdir()):
        raise DeploymentError("La versión preparada está vacía.")

    if PENDING.exists():
        raise DeploymentError("Ya existe una activación pendiente.")

    _atomic_json(PENDING, {"version": version})
    return version


def apply_pending_activation():
    if not PENDING.exists():
        return None

    try:
        data = json.loads(PENDING.read_text(encoding="utf-8"))
        version = data.get("version") if isinstance(data, dict) else None

        if not valid_version(version):
            raise DeploymentError("Solicitud de activación no válida.")

        candidate = VERSIONS / version
        if candidate.is_symlink() or not candidate.is_dir():
            raise DeploymentError("La versión pendiente no está disponible.")

        if not any(candidate.iterdir()):
            raise DeploymentError("La versión pendiente está vacía.")

        previous = activate_version(version)
        PENDING.unlink()
        return {"current": version, "previous": previous}

    except DeploymentError:
        raise
    except (OSError, ValueError, TypeError) as error:
        raise DeploymentError("No se pudo aplicar la activación pendiente.") from error
