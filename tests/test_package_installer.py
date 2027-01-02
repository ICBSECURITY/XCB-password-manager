import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import package_installer
from updater.deployment import DeploymentError


class PackageInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.versions = self.base / "versions"
        self.patch = patch.object(package_installer, "VERSIONS", self.versions)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def make_archive(self, name, content=b"XCB test"):
        archive = self.base / "test.tar.gz"
        with tarfile.open(archive, "w:gz") as bundle:
            info = tarfile.TarInfo(name)
            info.size = len(content)
            bundle.addfile(info, io.BytesIO(content))
        return archive

    def test_extract_valid_package(self):
        archive = self.make_archive("app/main.py")
        result = package_installer.prepare_package(archive, "3.0.1")
        self.assertEqual((result / "app/main.py").read_bytes(), b"XCB test")

    def test_reject_path_traversal(self):
        archive = self.make_archive("../outside.txt")
        with self.assertRaises(DeploymentError):
            package_installer.prepare_package(archive, "3.0.1")
        self.assertFalse((self.base / "outside.txt").exists())

    def test_reject_symlink(self):
        archive = self.base / "link.tar.gz"
        with tarfile.open(archive, "w:gz") as bundle:
            info = tarfile.TarInfo("link")
            info.type = tarfile.SYMTYPE
            info.linkname = "/tmp/outside"
            bundle.addfile(info)
        with self.assertRaises(DeploymentError):
            package_installer.prepare_package(archive, "3.0.1")

    def test_reject_package_without_app_entrypoint(self):
        archive = self.make_archive("main.py")
        with self.assertRaises(DeploymentError):
            package_installer.prepare_package(archive, "3.0.1")
        self.assertFalse((self.versions / "3.0.1").exists())

    def test_reject_invalid_version(self):
        archive = self.make_archive("main.py")
        with self.assertRaises(DeploymentError):
            package_installer.prepare_package(archive, "../outside")


if __name__ == "__main__":
    unittest.main(verbosity=2)
