import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


ROOT = Path(__file__).resolve().parents[1]


class PublishReleaseTests(unittest.TestCase):

    def test_creates_platform_manifest_and_valid_signature(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            private_path = base / "private.pem"
            public_path = base / "public.pem"
            archive = base / "xcb-test.zip"
            output = base / "output"

            key = Ed25519PrivateKey.generate()

            private_path.write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            private_path.chmod(0o600)

            public_path.write_bytes(
                key.public_key().public_bytes(
                    serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
            )

            archive.write_bytes(b"XCB test package")

            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "updater/publish_release.py"),
                    "--version", "3.1.0",
                    "--platform", "parrot-linux",
                    "--archive", str(archive),
                    "--url", "https://example.test/xcb-test.zip",
                    "--private-key", str(private_path),
                    "--output", str(output),
                ],
                cwd=ROOT,
                env={
                    **os.environ,
                    "PYTHONPATH": str(ROOT),
                },
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)

            manifest_path = output / "manifest-parrot-linux.json"
            signature_path = output / "manifest-parrot-linux.sig"

            self.assertTrue(manifest_path.is_file())
            self.assertTrue(signature_path.is_file())

            manifest_bytes = manifest_path.read_bytes()
            manifest = json.loads(manifest_bytes)

            self.assertEqual(manifest["version"], "3.1.0")
            self.assertEqual(manifest["platform"], "parrot-linux")

            signature = base64.b64decode(
                signature_path.read_bytes(),
                validate=True,
            )
            public_key = serialization.load_pem_public_key(
                public_path.read_bytes()
            )
            public_key.verify(signature, manifest_bytes)


    def test_rejects_invalid_versions(self):
        invalid_versions = ("3.0", "3.0.1.2", "v3.0.1", "abc")

        for version in invalid_versions:
            with self.subTest(version=version):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "updater/publish_release.py"),
                        "--version", version,
                        "--platform", "parrot-linux",
                        "--archive", "unused.zip",
                        "--url", "https://example.test/unused.zip",
                    ],
                    cwd=ROOT,
                    env={**os.environ, "PYTHONPATH": str(ROOT)},
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Versión no válida", result.stderr)


if __name__ == "__main__":
    unittest.main()
