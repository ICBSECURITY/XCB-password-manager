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


def _reject_symlink(path):
    if Path(path).is_symlink():
        raise DeploymentError("El archivo de control no puede ser un enlace simbólico.")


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
    _reject_symlink(PENDING)
    if not valid_version(version):
        raise DeploymentError("Versión no válida.")
    candidate = VERSIONS / version
    if candidate.is_symlink() or not candidate.is_dir():
        raise DeploymentError("La versión preparada no está disponible.")
    app_dir = candidate / "app"
    entrypoint = app_dir / "main.py"
    if app_dir.is_symlink() or not app_dir.is_dir():
        raise DeploymentError("El directorio app no es válido o es un enlace simbólico.")
    if entrypoint.is_symlink() or not entrypoint.is_file():
        raise DeploymentError("La versión no contiene app/main.py válido.")
    if PENDING.exists():
        raise DeploymentError("Ya existe una activación pendiente.")
    _atomic_json(PENDING, {"version": version})
    return version


def apply_pending_activation():
    _reject_symlink(PENDING)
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
        app_dir = candidate / "app"
        entrypoint = app_dir / "main.py"
        if app_dir.is_symlink() or not app_dir.is_dir():
            raise DeploymentError("El directorio app no es válido o es un enlace simbólico.")
        if entrypoint.is_symlink() or not entrypoint.is_file():
            raise DeploymentError("La versión no contiene app/main.py válido.")
        from updater.deployment import read_state

        current_state = read_state()

        if current_state.get("current") == version:
            previous = current_state.get("previous")
        else:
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
    try:
        _reject_symlink(STATE)
        _reject_symlink(_trial_path())
        _reject_symlink(_confirmed_path())
        trial_path = _trial_path()
        if not trial_path.is_file():
            return False
        trial = json.loads(trial_path.read_text(encoding="utf-8"))
        state = json.loads(STATE.read_text(encoding="utf-8"))
        version = trial.get("version") if isinstance(trial, dict) else None
        if not isinstance(state, dict) or not valid_version(version) or state.get("current") != version:
            return False
        _atomic_json(_confirmed_path(), {"version": version})
        return True
    except (OSError, ValueError, TypeError, DeploymentError):
        return False
