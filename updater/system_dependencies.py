"""Detección segura de dependencias del sistema para XCB."""

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path


SUPPORTED_SYSTEMS = {"parrot", "linuxmint", "mint"}


def read_os_release():
    result = {}

    try:
        for line in Path("/etc/os-release").read_text(
            encoding="utf-8"
        ).splitlines():
            if "=" not in line:
                continue

            key, value = line.split("=", 1)
            result[key] = value.strip().strip('"')
    except OSError:
        pass

    return result


def detect_system():
    data = read_os_release()
    system_id = data.get("ID", "").lower()
    id_like = data.get("ID_LIKE", "").lower().split()

    if system_id in SUPPORTED_SYSTEMS:
        return system_id

    if "linuxmint" in id_like:
        return "linuxmint"

    return system_id or "unknown"


def detect_desktop():
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    session = os.environ.get("DESKTOP_SESSION", "")

    values = f"{desktop} {session}".lower()

    if "kde" in values or "plasma" in values:
        return "KDE Plasma"

    return desktop or session or "unknown"


def detect_kwallet():
    if shutil.which("kwalletd6"):
        return "KWallet 6"

    if shutil.which("kwalletd5"):
        return "KWallet 5"

    return None


def detect_dbus_python():
    return importlib.util.find_spec("dbus") is not None


def package_installed(package):
    dpkg_query = shutil.which("dpkg-query")

    if not dpkg_query:
        return False

    try:
        result = subprocess.run(
            [
                dpkg_query,
                "-W",
                "-f=${Status}",
                package,
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

        return result.stdout.strip() == "install ok installed"

    except (OSError, subprocess.TimeoutExpired):
        return False


def inspect_dependencies():
    system = detect_system()
    desktop = detect_desktop()
    wallet = detect_kwallet()
    dbus_available = detect_dbus_python()

    return {
        "system": system,
        "supported": system in SUPPORTED_SYSTEMS,
        "desktop": desktop,
        "kwallet": wallet,
        "dbus_python": dbus_available,
        "packages": {
            "kwallet6": package_installed("kwallet6"),
            "kwalletmanager": package_installed("kwalletmanager"),
            "python3-dbus": package_installed("python3-dbus"),
        },
    }


if __name__ == "__main__":
    import json

    print(json.dumps(
        inspect_dependencies(),
        indent=4,
        ensure_ascii=False,
    ))


def launch_kwallet_manager():
    """Open the graphical KWallet manager for the current user."""
    executable = shutil.which("kwalletmanager6")

    if not executable:
        executable = shutil.which("kwalletmanager5")

    if not executable:
        executable = shutil.which("kwalletmanager")

    if not executable:
        return False

    try:
        subprocess.Popen(
            [executable],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False
