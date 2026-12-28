"""Detección multiplataforma de XCB Password Manager."""

import platform
import sys
from pathlib import Path


class PlatformInfoError(RuntimeError):
    pass


SUPPORTED_ARCHITECTURES = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "aarch64": "arm64",
    "arm64": "arm64",
}


def _architecture(machine):
    result = SUPPORTED_ARCHITECTURES.get(str(machine).lower())
    if not result:
        raise PlatformInfoError(
            f"Arquitectura no compatible: {machine or 'desconocida'}"
        )
    return result


def _linux_distribution(os_release_path):
    path = Path(os_release_path)
    try:
        values = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError as error:
        raise PlatformInfoError(
            "No se pudo identificar la distribución Linux."
        ) from error

    system_id = values.get("ID", "").lower()
    id_like = values.get("ID_LIKE", "").lower().split()

    if system_id == "parrot":
        return "parrot-linux"

    if system_id in {"linuxmint", "mint"} or "linuxmint" in id_like:
        return "mint-linux"

    return "linux"


def detect_platform(system=None, machine=None, os_release_path="/etc/os-release"):
    """Devuelve el identificador de plataforma y arquitectura de XCB."""

    system = (system or sys.platform).lower()
    machine = machine or platform.machine()
    architecture = _architecture(machine)

    if system.startswith("win"):
        return f"windows-{architecture}"

    if system == "darwin":
        return f"macos-{architecture}"

    if system.startswith("linux"):
        distribution = _linux_distribution(os_release_path)

        if distribution in {"parrot-linux", "mint-linux"}:
            return distribution

        return f"linux-{architecture}"

    raise PlatformInfoError(f"Sistema operativo no compatible: {system}")
