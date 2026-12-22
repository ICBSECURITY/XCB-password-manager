import os
from pathlib import Path

from updater.github_releases import release_urls, repository
from updater.client import fetch_bytes, download_update
from updater.install_flow import install_verified_package
from updater.startup import schedule_activation
from updater.verifier import verify_manifest, UpdateVerificationError
from updater.deployment import DeploymentError


def update_from_github(repo=None):
    repo = repo or repository()
    manifest_url, signature_url = release_urls(repo)

    manifest_bytes = fetch_bytes(manifest_url, max_bytes=1024 * 1024, require_https=True)
    signature = fetch_bytes(signature_url, max_bytes=256, require_https=True)

    manifest = verify_manifest(manifest_bytes, signature.decode("ascii").strip())

    from updater.client import CURRENT_PLATFORM, CURRENT_VERSION
    if manifest["platform"] != CURRENT_PLATFORM:
        raise DeploymentError("El paquete no corresponde a esta distribución.")
    if manifest["version"] == CURRENT_VERSION:
        return {"status": "up_to_date", "version": CURRENT_VERSION}

    archive = download_update(manifest)
    result = install_verified_package(manifest_bytes, signature.decode("ascii").strip(), archive)

    return {
        "status": "scheduled",
        "version": result["version"],
        "archive": str(archive),
        "message": "Actualización verificada. Se activará al iniciar XCB.",
    }
