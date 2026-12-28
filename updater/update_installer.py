from updater.github_releases import release_urls, repository
from updater.client import fetch_bytes, download_update, version_tuple
from updater.install_flow import install_verified_package
from updater.verifier import verify_manifest, UpdateVerificationError
from updater.deployment import DeploymentError


def update_from_github(repo=None):
    repo = repo or repository()
    manifest_url, signature_url = release_urls(repo)

    try:
        manifest_bytes = fetch_bytes(manifest_url, 1024 * 1024)
        signature_bytes = fetch_bytes(signature_url, 256)
        signature = signature_bytes.decode("ascii").strip()

        manifest = verify_manifest(manifest_bytes, signature)

        from updater.client import CURRENT_PLATFORM, CURRENT_VERSION

        if manifest["platform"] != CURRENT_PLATFORM:
            raise DeploymentError(
                "El paquete no corresponde a esta plataforma."
            )

        remote_version = version_tuple(manifest["version"])
        current_version = version_tuple(CURRENT_VERSION)

        if remote_version <= current_version:
            return {
                "status": "up_to_date",
                "version": CURRENT_VERSION,
            }

        archive = download_update(manifest)

        result = install_verified_package(
            manifest_bytes,
            signature,
            archive,
        )

        return {
            "status": "scheduled",
            "version": result["version"],
            "archive": str(archive),
            "message": "Actualización verificada. Se activará al iniciar XCB.",
        }

    except (OSError, ValueError, UnicodeError, UpdateVerificationError) as error:
        raise DeploymentError(
            "No se pudo verificar la actualización: " + str(error)
        ) from error
