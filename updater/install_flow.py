import shutil
from pathlib import Path

from updater.client import CURRENT_PLATFORM
from updater.deployment import DeploymentError
from updater.startup import schedule_activation
from updater.package_installer import prepare_package
from updater.verifier import (
    verify_artifact,
    verify_manifest,
    UpdateVerificationError,
)


def install_verified_package(manifest_bytes, signature, archive):
    try:
        manifest = verify_manifest(manifest_bytes, signature)
    except UpdateVerificationError as error:
        raise DeploymentError("Firma o manifiesto rechazado.") from error

    if manifest["platform"] != CURRENT_PLATFORM:
        raise DeploymentError("El paquete corresponde a otra plataforma.")

    artifact = manifest["artifact"]
    archive = Path(archive)

    if archive.is_symlink() or not archive.is_file():
        raise DeploymentError("Archivo de actualización no válido.")

    try:
        verify_artifact(
            archive,
            artifact["sha256"],
            artifact["size"],
        )
    except UpdateVerificationError as error:
        raise DeploymentError("Integridad del paquete no válida.") from error

    prepared = prepare_package(archive, manifest["version"])

    try:
        schedule_activation(manifest["version"])
        previous = None
    except Exception:
        if prepared.exists() and not prepared.is_symlink():
            shutil.rmtree(prepared)
        raise

    return {
        "version": manifest["version"],
        "previous": previous,
        "directory": str(prepared),
        "status": "scheduled",
    }
