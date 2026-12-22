import base64
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from updater import deployment, package_installer, install_flow, verifier, startup
from updater.deployment import DeploymentError


class InstallFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.versions = self.base / "versions"
        self.state = self.base / "deployment.json"
        self.public_path = self.base / "test-public.pem"

        self.patches = [
            patch.object(deployment, "VERSIONS", self.versions),
            patch.object(deployment, "STATE", self.state),
            patch.object(package_installer, "VERSIONS", self.versions),
            patch.object(verifier, "PUBLIC_KEY", self.public_path),
            patch.object(startup, "VERSIONS", self.versions),
            patch.object(startup, "PENDING", self.base / "pending.json"),
        ]
        for item in self.patches:
            item.start()

        self.private_key = Ed25519PrivateKey.generate()
        public_pem = self.private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.public_path.write_bytes(public_pem)

        self.archive = self.base / "xcb.tar.gz"
        with tarfile.open(self.archive, "w:gz") as bundle:
            content = b"XCB test application"
            info = tarfile.TarInfo("app/main.py")
            info.size = len(content)
            bundle.addfile(info, io.BytesIO(content))

        self.manifest = {
            "version": "3.0.1",
            "platform": install_flow.CURRENT_PLATFORM,
            "artifact": {
                "filename": "xcb.tar.gz",
                "sha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
                "size": self.archive.stat().st_size,
                "url": "https://updates.example.invalid/xcb.tar.gz",
            },
        }
        self.manifest_bytes = json.dumps(
            self.manifest, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.signature = base64.b64encode(
            self.private_key.sign(self.manifest_bytes)
        ).decode("ascii")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def install(self):
        return install_flow.install_verified_package(
            self.manifest_bytes, self.signature, self.archive
        )

    def test_signed_package_is_activated(self):
        result = self.install()
        self.assertEqual(result["status"], "scheduled")
        self.assertTrue(
            (self.versions / "3.0.1" / "app" / "main.py").is_file()
        )
        self.assertTrue((self.base / "pending.json").exists())

        # La instalación programa la activación, pero no cambia la versión activa.
        self.assertFalse(self.state.exists())
        pending = json.loads((self.base / "pending.json").read_text())
        self.assertEqual(pending, {"version": "3.0.1"})

    def test_invalid_signature_is_rejected(self):
        with self.assertRaises(DeploymentError):
            install_flow.install_verified_package(
                self.manifest_bytes, base64.b64encode(b"x" * 64).decode(),
                self.archive,
            )
        self.assertFalse((self.versions / "3.0.1").exists())

    def test_tampered_package_is_rejected(self):
        self.archive.write_bytes(b"tampered")
        with self.assertRaises(DeploymentError):
            self.install()
        self.assertFalse((self.versions / "3.0.1").exists())

    def test_wrong_platform_is_rejected(self):
        self.manifest["platform"] = "unknown-platform"
        altered = json.dumps(
            self.manifest, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        signature = base64.b64encode(
            self.private_key.sign(altered)
        ).decode("ascii")

        with self.assertRaises(DeploymentError):
            install_flow.install_verified_package(
                altered, signature, self.archive
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
