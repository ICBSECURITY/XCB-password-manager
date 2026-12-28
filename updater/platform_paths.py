"""Rutas de almacenamiento multiplataforma para XCB."""

import os
import sys
from pathlib import Path


class PlatformPathError(RuntimeError):
    pass


def _absolute_path(value, name):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise PlatformPathError(f"{name} debe ser una ruta absoluta.")
    return path


def get_data_home(system=None, environ=None, home=None):
    system = (system or sys.platform).lower()
    env = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)

    override = env.get("XCB_DATA_HOME")
    if override:
        return _absolute_path(override, "XCB_DATA_HOME")

    if system.startswith("win"):
        base = env.get("LOCALAPPDATA")
        if base:
            return _absolute_path(base, "LOCALAPPDATA") / "XCB" / "Password Manager"
        return home / "AppData" / "Local" / "XCB" / "Password Manager"

    if system == "darwin":
        return home / "Library" / "Application Support" / "XCB Password Manager"

    if system.startswith("linux"):
        xdg = env.get("XDG_DATA_HOME")
        if xdg:
            return _absolute_path(xdg, "XDG_DATA_HOME") / "xcb-password-manager"
        return home / ".local" / "share" / "xcb-password-manager"

    raise PlatformPathError(f"Sistema operativo no compatible: {system}")


def get_install_home(system=None, environ=None, home=None):
    """Directorio de instalación y versiones administradas por XCB."""
    return get_data_home(system, environ, home)


def get_launcher_directory(system=None, environ=None, home=None):
    system = (system or sys.platform).lower()
    env = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)

    if system.startswith("win"):
        base = env.get("LOCALAPPDATA")
        if base:
            return _absolute_path(base, "LOCALAPPDATA") / "Programs" / "XCB"
        return home / "AppData" / "Local" / "Programs" / "XCB"

    if system == "darwin":
        return home / "Applications"

    if system.startswith("linux"):
        return home / ".local" / "bin"

    raise PlatformPathError(f"Sistema operativo no compatible: {system}")
