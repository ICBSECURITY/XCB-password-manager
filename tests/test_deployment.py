import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import deployment


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.versions = self.base / "versions"
        self.state = self.base / "deployment.json"
        self.patches = [
            patch.object(deployment, "VERSIONS", self.versions),
            patch.object(deployment, "STATE", self.state),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def prepare(self, version):
        folder = self.versions / version
        folder.mkdir(parents=True)
        (folder / "VERSION.txt").write_text(version)
        return folder

    def test_activate_and_rollback(self):
        self.prepare("3.0.0")
        self.prepare("3.0.1")
        deployment.activate_version("3.0.0")
        deployment.activate_version("3.0.1")
        self.assertEqual(deployment.rollback(), "3.0.0")
        self.assertEqual(deployment.read_state()["current"], "3.0.0")

    def test_reject_missing_version(self):
        with self.assertRaises(deployment.DeploymentError):
            deployment.activate_version("3.0.9")

    def test_reject_invalid_version(self):
        with self.assertRaises(deployment.DeploymentError):
            deployment.activate_version("../other")

    def test_reject_symlink(self):
        self.versions.mkdir(parents=True)
        target = self.base / "outside"
        target.mkdir()
        (target / "VERSION.txt").write_text("3.0.2")
        (self.versions / "3.0.2").symlink_to(target)
        with self.assertRaises(deployment.DeploymentError):
            deployment.activate_version("3.0.2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
