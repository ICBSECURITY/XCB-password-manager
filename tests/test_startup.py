import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import deployment, startup
from updater.deployment import DeploymentError


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.versions = self.base / "versions"
        self.state = self.base / "deployment.json"
        self.pending = self.base / "pending.json"

        self.patches = [
            patch.object(deployment, "VERSIONS", self.versions),
            patch.object(deployment, "STATE", self.state),
            patch.object(startup, "VERSIONS", self.versions),
            patch.object(startup, "STATE", self.state),
            patch.object(startup, "PENDING", self.pending),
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

    def test_schedule_and_apply(self):
        self.prepare("3.0.1")
        startup.schedule_activation("3.0.1")
        self.assertTrue(self.pending.exists())

        result = startup.apply_pending_activation()
        self.assertEqual(result["current"], "3.0.1")
        self.assertFalse(self.pending.exists())
        self.assertEqual(deployment.read_state()["current"], "3.0.1")

    def test_no_pending_update(self):
        self.assertIsNone(startup.apply_pending_activation())

    def test_reject_missing_version(self):
        with self.assertRaises(DeploymentError):
            startup.schedule_activation("3.0.9")

    def test_reject_invalid_pending_request(self):
        self.pending.write_text(json.dumps({"version": "../outside"}))
        with self.assertRaises(DeploymentError):
            startup.apply_pending_activation()
        self.assertTrue(self.pending.exists())



    def test_activation_failure_preserves_pending_and_state(self):
        self.prepare("3.0.2")
        startup.schedule_activation("3.0.2")

        with patch.object(
            startup,
            "activate_version",
            side_effect=DeploymentError("Fallo simulado de activación."),
        ):
            with self.assertRaises(DeploymentError):
                startup.apply_pending_activation()

        self.assertTrue(self.pending.exists())
        self.assertFalse(self.state.exists())
        pending = json.loads(self.pending.read_text())
        self.assertEqual(pending, {"version": "3.0.2"})

if __name__ == "__main__":
    unittest.main(verbosity=2)
