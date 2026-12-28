import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_KEY = ROOT / "updater/keys/icb_ed25519_public.pem"

ALLOWED_PLATFORMS = {
    "parrot-linux",
    "mint-linux",
    "linux-x86_64",
    "linux-arm64",
    "windows-x86_64",
    "windows-arm64",
    "macos-x86_64",
    "macos-arm64",
}


class UpdateVerificationError(Exception):
    pass


def verify_manifest(manifest_bytes, signature_b64):
    try:
        public_key = serialization.load_pem_public_key(
            PUBLIC_KEY.read_bytes()
        )

        if not isinstance(public_key, Ed25519PublicKey):
            raise UpdateVerificationError("Clave pública no válida.")

        signature = base64.b64decode(signature_b64, validate=True)
        public_key.verify(signature, manifest_bytes)

        manifest = json.loads(manifest_bytes.decode("utf-8"))

        if not isinstance(manifest, dict):
            raise UpdateVerificationError("Manifiesto no válido.")

        version = manifest.get("version")
        platform = manifest.get("platform")
        artifact = manifest.get("artifact")

        if not isinstance(version, str) or not re.fullmatch(
            r"\d+\.\d+\.\d+", version
        ):
            raise UpdateVerificationError("Versión no válida.")

        if platform not in ALLOWED_PLATFORMS:
            raise UpdateVerificationError("Plataforma no permitida.")

        if not isinstance(artifact, dict):
            raise UpdateVerificationError("Artefacto no válido.")

        release_notes = manifest.get("release_notes", "")
        if (
            not isinstance(release_notes, str)
            or len(release_notes) > 12000
        ):
            raise UpdateVerificationError("Notas de versión no válidas.")

        filename = artifact.get("filename")
        digest = artifact.get("sha256")
        size = artifact.get("size")
        url = artifact.get("url")

        if not isinstance(filename, str) or Path(filename).name != filename:
            raise UpdateVerificationError("Nombre de archivo no válido.")

        if not isinstance(digest, str) or not re.fullmatch(
            r"[a-f0-9]{64}", digest
        ):
            raise UpdateVerificationError("SHA-256 no válido.")

        if type(size) is not int or size <= 0:
            raise UpdateVerificationError("Tamaño no válido.")

        parsed_url = urlparse(url) if isinstance(url, str) else None
        if not parsed_url or parsed_url.scheme != "https" or not parsed_url.netloc:
            raise UpdateVerificationError("URL HTTPS no válida.")

        return manifest

    except UpdateVerificationError:
        raise
    except Exception as error:
        raise UpdateVerificationError(
            "Firma o manifiesto rechazado."
        ) from error


def verify_artifact(path, expected_sha256, expected_size):
    path = Path(path)

    if not path.is_file():
        raise UpdateVerificationError("No existe el paquete.")

    if path.stat().st_size != expected_size:
        raise UpdateVerificationError("Tamaño del paquete incorrecto.")

    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    if digest != expected_sha256:
        raise UpdateVerificationError("Integridad SHA-256 incorrecta.")

    return True
