import hashlib
import json
import re
import tempfile
import urllib.request
from urllib.parse import urlparse
from pathlib import Path

from updater.paths import STAGING

from updater.verifier import (
    verify_manifest,
    verify_artifact,
    UpdateVerificationError,
)

CURRENT_VERSION = "3.0.1"
from updater.platform_info import detect_platform
CURRENT_PLATFORM = detect_platform()
MAX_MANIFEST_SIZE = 1024 * 1024
MAX_SIGNATURE_SIZE = 256
MAX_ARTIFACT_SIZE = 200 * 1024 * 1024
TIMEOUT = 20



def require_https(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise UpdateVerificationError(
            "Conexión rechazada: se requiere una dirección HTTPS válida."
        )



def fetch_bytes(url, limit):
    require_https(url)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ICB-XCB-Updater/3.0"},
    )

    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        require_https(response.geturl())
        if response.status != 200:
            raise UpdateVerificationError("Respuesta del servidor no válida.")

        if response.headers.get("Content-Length"):
            length = int(response.headers["Content-Length"])
            if length > limit:
                raise UpdateVerificationError("Descarga demasiado grande.")

        data = response.read(limit + 1)

    if len(data) > limit:
        raise UpdateVerificationError("Se superó el tamaño permitido.")

    return data


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d+\.\d+\.\d+", value
    ):
        raise UpdateVerificationError("Versión no válida.")
    return tuple(int(part) for part in value.split("."))


def check_update(manifest_url, signature_url):
    manifest_bytes = fetch_bytes(manifest_url, MAX_MANIFEST_SIZE)
    signature = fetch_bytes(signature_url, MAX_SIGNATURE_SIZE).decode("ascii").strip()

    manifest = verify_manifest(manifest_bytes, signature)

    if manifest["platform"] != CURRENT_PLATFORM:
        raise UpdateVerificationError("Actualización para otra plataforma.")

    if version_tuple(manifest["version"]) <= version_tuple(CURRENT_VERSION):
        return {"available": False, "version": CURRENT_VERSION}

    return {
        "available": True,
        "version": manifest["version"],
        "manifest": manifest,
    }


def download_update(manifest):
    artifact = manifest["artifact"]
    expected_size = artifact["size"]

    if expected_size > MAX_ARTIFACT_SIZE:
        raise UpdateVerificationError("Paquete superior al límite permitido.")

    STAGING.mkdir(parents=True, exist_ok=True)
    STAGING.chmod(0o700)

    filename = artifact["filename"]
    destination = STAGING / filename

    if destination.exists():
        raise UpdateVerificationError(
            "Ya existe un paquete con ese nombre. Revísalo antes de continuar."
        )

    require_https(artifact["url"])

    request = urllib.request.Request(
        artifact["url"],
        headers={"User-Agent": "ICB-XCB-Updater/3.0"},
    )

    temporary_path = None

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            require_https(response.geturl())
            if response.status != 200:
                raise UpdateVerificationError("No se pudo descargar el paquete.")

            with tempfile.NamedTemporaryFile(
                dir=STAGING, prefix=".xcb-", suffix=".part", delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                digest = hashlib.sha256()
                total = 0

                while True:
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break

                    total += len(chunk)
                    if total > expected_size or total > MAX_ARTIFACT_SIZE:
                        raise UpdateVerificationError(
                            "El paquete supera el tamaño declarado."
                        )

                    digest.update(chunk)
                    temporary.write(chunk)

                temporary.flush()

        if total != expected_size:
            raise UpdateVerificationError("Tamaño descargado incorrecto.")

        if digest.hexdigest() != artifact["sha256"]:
            raise UpdateVerificationError("SHA-256 del paquete incorrecto.")

        verify_artifact(
            temporary_path,
            artifact["sha256"],
            artifact["size"],
        )

        temporary_path.replace(destination)
        destination.chmod(0o600)

        return destination

    except Exception:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()
        raise


if __name__ == "__main__":
    print("ICB Update Client 3.0")
    print("Cliente preparado.")
    print("Falta configurar las direcciones HTTPS del servidor central.")
