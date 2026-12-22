import os
import shutil
import tempfile
from pathlib import Path

from updater.deployment import DeploymentError, STATE, read_state
from updater.install_flow import install_verified_package
from updater.startup import apply_pending_activation


def install_initial_package(manifest_bytes, signature, archive, bin_dir=None):
    """Install the first signed XCB version for the current user."""

    state = read_state()
    if state.get("current") is not None:
        raise DeploymentError(
            "Ya existe una instalación. Utiliza el procedimiento de actualización."
        )

    if bin_dir is None:
        bin_dir = Path.home() / ".local" / "bin"
    else:
        bin_dir = Path(bin_dir).expanduser()

    if not bin_dir.is_absolute():
        raise DeploymentError("El directorio del lanzador debe ser absoluto.")

    launcher = bin_dir / "xcb-password-manager"

    if launcher.exists() or launcher.is_symlink():
        raise DeploymentError(
            "Ya existe un lanzador. No se sobrescribirá."
        )

    result = install_verified_package(
        manifest_bytes,
        signature,
        archive,
    )

    version_dir = Path(result["directory"])
    source = version_dir / "updater" / "launcher_entry.py"

    if source.is_symlink() or not source.is_file():
        raise DeploymentError("El paquete no contiene un lanzador válido.")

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

        temporary.chmod(0o755)
        os.replace(temporary, launcher)
        installed = True

        activation = apply_pending_activation()

        if not activation or activation.get("current") != result["version"]:
            raise DeploymentError("La activación inicial no se completó.")

        return {
            "version": result["version"],
            "launcher": str(launcher),
            "status": "installed",
        }

    except Exception:
        if temporary and temporary.exists():
            temporary.unlink()

        if installed and launcher.exists():
            launcher.unlink()

        raise
