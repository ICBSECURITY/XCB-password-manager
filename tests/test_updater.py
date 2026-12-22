import hashlib
import tempfile
import unittest
from pathlib import Path

from updater.client import version_tuple
from updater.verifier import verify_artifact, UpdateVerificationError


class UpdaterTests(unittest.TestCase):

    def test_version_comparison(self):
        self.assertGreater(version_tuple("3.0.1"), version_tuple("3.0.0"))

    def test_valid_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "package.tar.gz"
            content = b"ICB XCB TEST PACKAGE"
            package.write_bytes(content)

            digest = hashlib.sha256(content).hexdigest()
            self.assertTrue(verify_artifact(package, digest, len(content)))

    def test_modified_package_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "package.tar.gz"
            package.write_bytes(b"PAQUETE ALTERADO")

            with self.assertRaises(UpdateVerificationError):
                verify_artifact(package, "a" * 64, 1024)


if __name__ == "__main__":
    unittest.main(verbosity=2)
