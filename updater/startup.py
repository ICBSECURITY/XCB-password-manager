import json
import os
import tempfile
from pathlib import Path

from updater.deployment import (
    VERSIONS, STATE, DeploymentError, activate_version, valid_version,
)

PENDING = STATE.parent / "pending.json"


def _trial_path():
    return STATE.parent / "startup_trial.json"


def _confirmed_path():
    return STATE.parent / "startup_confirmed.json"


def _atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".xcb-startup-", dir=path.parent)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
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

        if valid_version(previous):
            try:
                _confirmed_path().unlink(missing_ok=True)
                _atomic_json(_trial_path(), {
                    "version": version,
                    "previous": previous,
                })
            except Exception:
                from updater.deployment import rollback
                rollback()
                raise

        PENDING.unlink(missing_ok=True)
        return {"current": version, "previous": previous}

    except DeploymentError:
        raise
    except (OSError, ValueError, TypeError) as error:
        raise DeploymentError(
            "No se pudo aplicar la activación pendiente."
        ) from error


def confirm_startup():
    trial_path = _trial_path()
    if not trial_path.is_file():
        return False

    try:
        trial = json.loads(trial_path.read_text(encoding="utf-8"))
        state = json.loads(STATE.read_text(encoding="utf-8"))
        version = trial.get("version") if isinstance(trial, dict) else None

        if not valid_version(version) or state.get("current") != version:
            return False

        _atomic_json(_confirmed_path(), {"version": version})
        return True
    except (OSError, ValueError, TypeError):
        return False
