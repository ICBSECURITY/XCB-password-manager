import argparse
import base64
import hashlib
import json
import re
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--platform", required=True, choices=[
        "parrot-linux",
        "mint-linux",
        "linux-x86_64",
        "linux-arm64",
        "windows-x86_64",
        "windows-arm64",
        "macos-x86_64",
        "macos-arm64",
    ])
    parser.add_argument("--archive", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--notes-file")
    parser.add_argument("--private-key", default="publisher/keys/icb_ed25519_private.pem")
    parser.add_argument("--output", default="release/publish")
    args = parser.parse_args()

    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        raise SystemExit("Versión no válida.")
    if not args.url.startswith("https://"):
        raise SystemExit("La URL del paquete debe usar HTTPS.")

    archive = Path(args.archive)
    key_path = Path(args.private_key)
    if archive.is_symlink() or not archive.is_file():
        raise SystemExit("Paquete no válido.")
    if key_path.is_symlink() or not key_path.is_file():
        raise SystemExit("No se encuentra la clave privada local.")

    key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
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
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    signature = base64.b64encode(key.sign(raw))

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").write_bytes(raw)
    (output / "manifest.sig").write_bytes(signature)
    print("Manifiesto y firma creados en:", output)


if __name__ == "__main__":
    main()
