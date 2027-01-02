import argparse
import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from updater.verifier import ALLOWED_PLATFORMS


def main():
    parser = argparse.ArgumentParser(
        description="Generador de manifiestos firmados de XCB."
    )
    parser.add_argument("--version", required=True)
    parser.add_argument("--platform", required=True, choices=sorted(ALLOWED_PLATFORMS))
    parser.add_argument("--archive", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--notes-file")
    parser.add_argument(
        "--private-key",
        default="publisher/keys/icb_ed25519_private.pem",
    )
    parser.add_argument("--output", default="release/publish")
    args = parser.parse_args()

    parts = args.version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise SystemExit("Versión no válida.")

    parsed_url = urlparse(args.url)
    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise SystemExit("La URL del paquete debe utilizar HTTPS.")

    archive = Path(args.archive)
    key_path = Path(args.private_key)

    if archive.is_symlink() or not archive.is_file():
        raise SystemExit("Paquete no válido.")

    if key_path.is_symlink() or not key_path.is_file():
        raise SystemExit("No se encuentra la clave privada local.")

    if key_path.stat().st_mode & 0o077:
        raise SystemExit(
            "La clave privada tiene permisos demasiado abiertos. "
            "Utiliza chmod 600."
        )

    try:
        key = serialization.load_pem_private_key(
            key_path.read_bytes(),
            password=None,
        )
    except (ValueError, TypeError) as error:
        raise SystemExit("No se pudo cargar la clave privada.") from error

    if not isinstance(key, Ed25519PrivateKey):
        raise SystemExit("La clave no es Ed25519.")

    data = archive.read_bytes()

    release_notes = ""
    if args.notes_file:
        notes_path = Path(args.notes_file)
        if notes_path.is_symlink() or not notes_path.is_file():
            raise SystemExit("Archivo de novedades no válido.")

        release_notes = notes_path.read_text(encoding="utf-8").strip()
        if len(release_notes) > 12000:
            raise SystemExit("Las novedades superan el límite permitido.")

    manifest = {
        "version": args.version,
        "platform": args.platform,
        "release_notes": release_notes,
        "artifact": {
            "filename": archive.name,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "url": args.url,
        },
    }

    raw = json.dumps(
        manifest,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    signature = base64.b64encode(key.sign(raw))

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    manifest_path = output / f"manifest-{args.platform}.json"
    signature_path = output / f"manifest-{args.platform}.sig"

    manifest_path.write_bytes(raw)
    signature_path.write_bytes(signature)

    print("Manifiesto firmado creado correctamente.")
    print("Plataforma:", args.platform)
    print("Manifiesto:", manifest_path)
    print("Firma:", signature_path)


if __name__ == "__main__":
    main()
