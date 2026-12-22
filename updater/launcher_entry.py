#!/usr/bin/env python3
"""Stable, standard-library-only entry point for installed XCB versions."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def get_data_home():
    override = os.environ.get("XCB_DATA_HOME")
    if override:
        path = Path(override).expanduser()
        if not path.is_absolute():
            raise RuntimeError("XCB_DATA_HOME debe ser una ruta absoluta")
        return path

    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    if not base.is_absolute():
        raise RuntimeError("XDG_DATA_HOME debe ser una ruta absoluta")
    return base / "xcb-password-manager"


def main():
    try:
        data_home = get_data_home()
        state_file = data_home / "deployment.json"

        if state_file.is_symlink() or not state_file.is_file():
            raise RuntimeError("No existe una instalación inicial válida")

        state = json.loads(state_file.read_text(encoding="utf-8"))
        version = state.get("current") if isinstance(state, dict) else None

        if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
            raise RuntimeError("La versión activa del despliegue no es válida")

        version_dir = data_home / "versions" / version
        updater_dir = version_dir / "updater"
        module_file = updater_dir / "launcher.py"
        init_file = updater_dir / "__init__.py"

        for path in (version_dir, updater_dir):
            if path.is_symlink() or not path.is_dir():
                raise RuntimeError("La instalación contiene una ruta no válida")

        for path in (module_file, init_file):
            if path.is_symlink() or not path.is_file():
                raise RuntimeError("Falta el lanzador de la versión instalada")

        env = os.environ.copy()
        env["XCB_DATA_HOME"] = str(data_home.resolve())

        result = subprocess.run(
            [sys.executable, "-m", "updater.launcher", *sys.argv[1:]],
            cwd=str(version_dir),
            env=env,
            check=False,
        )
        return result.returncode

    except (OSError, ValueError, RuntimeError, TypeError) as exc:
        print(f"XCB Password Manager: no se pudo iniciar: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
