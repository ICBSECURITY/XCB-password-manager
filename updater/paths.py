import os
from pathlib import Path


def _absolute_directory(value, name):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise RuntimeError(f"{name} debe ser una ruta absoluta.")
    return path


def get_data_home():
    override = os.environ.get("XCB_DATA_HOME")
    if override:
        return _absolute_directory(override, "XCB_DATA_HOME")

    default = Path.home() / ".local" / "share"
    xdg_value = os.environ.get("XDG_DATA_HOME")
    base = _absolute_directory(xdg_value, "XDG_DATA_HOME") if xdg_value else default

    return base / "xcb-password-manager"


APP_DATA = get_data_home()
VERSIONS = APP_DATA / "versions"
STATE = APP_DATA / "deployment.json"
PENDING = APP_DATA / "pending.json"
STAGING = APP_DATA / "staging"
