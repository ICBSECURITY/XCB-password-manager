#!/usr/bin/env python3
"""Lanzador estable con recuperación automática de versiones."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def get_data_home(system=None, environ=None, home=None):
    """Obtiene la ruta de datos del usuario en cada sistema operativo."""
    system = (system or sys.platform).lower()
    env = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)

    override = env.get("XCB_DATA_HOME")
    if override:
        path = Path(override).expanduser()
        if not path.is_absolute():
            raise RuntimeError("XCB_DATA_HOME debe ser una ruta absoluta")
        return path

    if system.startswith("win"):
        base = env.get("LOCALAPPDATA")
        if base:
            path = Path(base).expanduser()
            if not path.is_absolute():
                raise RuntimeError("LOCALAPPDATA debe ser una ruta absoluta")
            return path / "XCB" / "Password Manager"
        return home / "AppData" / "Local" / "XCB" / "Password Manager"

    if system == "darwin":
        return home / "Library" / "Application Support" / "XCB Password Manager"

    if system.startswith("linux"):
        xdg = env.get("XDG_DATA_HOME")
        if xdg:
            base = Path(xdg).expanduser()
            if not base.is_absolute():
                raise RuntimeError("XDG_DATA_HOME debe ser una ruta absoluta")
        else:
            base = home / ".local" / "share"
        return base / "xcb-password-manager"

    raise RuntimeError(f"Sistema operativo no compatible: {system}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".xcb-launcher-", dir=path.parent)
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


def valid_version(value):
    return isinstance(value, str) and bool(VERSION_RE.fullmatch(value))


def run_version(data_home, version, args):
    if not valid_version(version):
        raise RuntimeError("La versión indicada no es válida")

    version_dir = data_home / "versions" / version
    updater_dir = version_dir / "updater"
    module_file = updater_dir / "launcher.py"
    init_file = updater_dir / "__init__.py"

    for path in (version_dir, updater_dir):
        if path.is_symlink() or not path.is_dir():
            raise RuntimeError(f"Directorio de versión no válido: {path}")

    for path in (module_file, init_file):
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f"Archivo de arranque no válido: {path}")

    env = os.environ.copy()
    env["XCB_DATA_HOME"] = str(data_home.resolve())

    return subprocess.run(
        [sys.executable, "-m", "updater.launcher", *args],
        cwd=str(version_dir),
        env=env,
        check=False,
    ).returncode


def _main():
    data_home = get_data_home()
    state_file = data_home / "deployment.json"
    trial_file = data_home / "startup_trial.json"
    confirmed_file = data_home / "startup_confirmed.json"

    if state_file.is_symlink() or not state_file.is_file():
        raise RuntimeError("No existe una instalación inicial válida")

    state = read_json(state_file)
    if not isinstance(state, dict):
        raise RuntimeError("Estado de instalación no válido")

    current = state.get("current")
    if not valid_version(current):
        raise RuntimeError("La versión activa no es válida")

    trial = None
    if trial_file.is_file() and not trial_file.is_symlink():
        try:
            candidate = read_json(trial_file)
            if (
                isinstance(candidate, dict)
                and candidate.get("version") == current
                and valid_version(candidate.get("previous"))
            ):
                trial = candidate
        except (OSError, ValueError, TypeError):
            trial = None

    if trial:
        confirmed_file.unlink(missing_ok=True)

    try:
        result = run_version(data_home, current, sys.argv[1:])
    except (OSError, ValueError, RuntimeError, TypeError) as error:
        print(f"XCB: error al iniciar {current}: {error}", file=sys.stderr)
        result = 1

    if not trial:
        return result

    confirmed = False
    if confirmed_file.is_file() and not confirmed_file.is_symlink():
        try:
            marker = read_json(confirmed_file)
            confirmed = (
                isinstance(marker, dict)
                and marker.get("version") == current
            )
        except (OSError, ValueError, TypeError):
            confirmed = False

    if confirmed or result == 0:
        trial_file.unlink(missing_ok=True)
        confirmed_file.unlink(missing_ok=True)
        return result

    previous = trial["previous"]
    previous_dir = data_home / "versions" / previous
    if previous_dir.is_symlink() or not previous_dir.is_dir():
        print("XCB: no se puede restaurar la versión anterior.", file=sys.stderr)
        return result

    state["current"] = previous
    state["previous"] = current
    atomic_json(state_file, state)
    trial_file.unlink(missing_ok=True)
    confirmed_file.unlink(missing_ok=True)

    print(
        f"XCB: la versión {current} falló al arrancar. "
        f"Se restaura la versión {previous}.",
        file=sys.stderr,
    )

    try:
        return run_version(data_home, previous, sys.argv[1:])
    except (OSError, ValueError, RuntimeError, TypeError) as error:
        print(f"XCB: tampoco se pudo iniciar {previous}: {error}", file=sys.stderr)
        return 1


def main():
    try:
        return _main()
    except (OSError, ValueError, RuntimeError, TypeError) as exc:
        print(f"XCB Password Manager: no se pudo iniciar: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
