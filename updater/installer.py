import os
import shutil
import sys
import tempfile
from pathlib import Path

from updater.deployment import DeploymentError, read_state
from updater.install_flow import install_verified_package
from updater.startup import apply_pending_activation
from updater.platform_paths import (
    PlatformPathError,
    get_launcher_directory,
)
from updater.system_dependencies import inspect_dependencies


def _launcher_details(version_dir, system=None):
    system = (system or sys.platform).lower()

    if system.startswith("linux"):
        return (
            version_dir / "updater" / "launcher_entry.py",
            "xcb-password-manager",
            True,
        )

    if system.startswith("win"):
        return (
            version_dir / "updater" / "launcher_entry.exe",
            "xcb-password-manager.exe",
            False,
        )

    if system == "darwin":
        return (
            version_dir / "updater" / "launcher_entry",
            "xcb-password-manager",
            False,
        )

    raise DeploymentError(
        f"Sistema operativo no compatible: {system}"
    )


def install_initial_package(
    manifest_bytes, signature, archive, bin_dir=None
):
    """Instala el primer paquete firmado para el usuario actual."""

    state = read_state()
    if state.get("current") is not None:
        raise DeploymentError(
            "Ya existe una instalación. Utiliza el procedimiento de actualización."
        )

    try:
        if bin_dir is None:
            bin_dir = get_launcher_directory()
        else:
            bin_dir = Path(bin_dir).expanduser()
    except PlatformPathError as exc:
        raise DeploymentError(str(exc)) from exc

    if not bin_dir.is_absolute():
        raise DeploymentError(
            "El directorio del lanzador debe ser absoluto."
        )

    result = install_verified_package(
        manifest_bytes,
        signature,
        archive,
    )

    version_dir = Path(result["directory"])
    source, launcher_name, needs_chmod = _launcher_details(version_dir)
    launcher = bin_dir / launcher_name

    if source.is_symlink() or not source.is_file():
        if sys.platform.startswith("linux"):
            raise DeploymentError(
                "El paquete no contiene un lanzador Python válido."
            )
        raise DeploymentError(
            "El paquete no contiene el ejecutable nativo requerido "
            "para este sistema. No se instalará un lanzador Python "
            "como si fuera un ejecutable autónomo."
        )

    if launcher.exists() or launcher.is_symlink():
        raise DeploymentError(
            "Ya existe un lanzador. No se sobrescribirá."
        )

    if sys.platform.startswith("linux"):
        dependencies = inspect_dependencies()
        if (
            dependencies["supported"]
            and dependencies["desktop"] == "KDE Plasma"
            and (
                not dependencies["kwallet"]
                or not dependencies["dbus_python"]
            )
        ):
            print(
                "AVISO: KWallet o Python D-Bus no están disponibles. "
                "La instalación continuará sin bloquearse."
            )

    bin_dir.mkdir(parents=True, exist_ok=True)

    temporary = None
    installed = False

    try:
        fd, temporary_name = tempfile.mkstemp(
            prefix=".xcb-launcher-",
            dir=bin_dir,
        )
        temporary = Path(temporary_name)

        with os.fdopen(fd, "wb") as output:
            with source.open("rb") as input_file:
                shutil.copyfileobj(input_file, output)
            output.flush()
            os.fsync(output.fileno())

        if needs_chmod:
            temporary.chmod(0o755)

        os.replace(temporary, launcher)
        installed = True

        activation = apply_pending_activation()

        if not activation or activation.get("current") != result["version"]:
            raise DeploymentError(
                "La activación inicial no se completó."
            )

        return {
            "version": result["version"],
            "launcher": str(launcher),
            "status": "installed",
        }

    except Exception:
        if temporary and temporary.exists():
            temporary.unlink()

        if installed and (launcher.exists() or launcher.is_symlink()):
            launcher.unlink()

        raise
