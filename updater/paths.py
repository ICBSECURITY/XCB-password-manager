"""Rutas centrales de XCB Password Manager."""

import os
import sys

from updater.platform_paths import get_data_home as _platform_get_data_home


def get_data_home():
    """Obtiene el directorio de datos de XCB para el sistema actual."""
    return _platform_get_data_home(
        system=sys.platform,
        environ=os.environ,
    )


APP_DATA = get_data_home()
VERSIONS = APP_DATA / "versions"
STATE = APP_DATA / "deployment.json"
PENDING = APP_DATA / "pending.json"
STAGING = APP_DATA / "staging"
