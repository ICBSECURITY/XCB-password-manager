import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import deployment, launcher
from updater.deployment import DeploymentError


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.versions = self.base / "versions"
        self.state = self.base / "deployment.json"
        self.patches = [
            patch.object(deployment, "VERSIONS", self.versions),
            patch.object(deployment, "STATE", self.state),
            patch.object(launcher, "VERSIONS", self.versions),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_resolves_active_entrypoint(self):
        entry = self.versions / "3.0.1" / "app" / "main.py"
        entry.parent.mkdir(parents=True)
        entry.write_text("print('test')", encoding="utf-8")
        deployment.save_state({"current": "3.0.1", "previous": None})

        self.assertEqual(launcher.resolve_current_entrypoint(), entry.resolve())

    def test_rejects_missing_active_version(self):
        with self.assertRaises(DeploymentError):
            launcher.resolve_current_entrypoint()

    def test_rejects_missing_entrypoint(self):
        folder = self.versions / "3.0.1"
        folder.mkdir(parents=True)
        deployment.save_state({"current": "3.0.1", "previous": None})

        with self.assertRaises(DeploymentError):
            launcher.resolve_current_entrypoint()



    def test_launcher_resolves_previous_version_after_rollback(self):
        old_entry = self.versions / "3.0.0" / "app" / "main.py"
        new_entry = self.versions / "3.0.1" / "app" / "main.py"

        old_entry.parent.mkdir(parents=True)
        new_entry.parent.mkdir(parents=True)
        old_entry.write_text("print('old')", encoding="utf-8")
        new_entry.write_text("print('new')", encoding="utf-8")

        deployment.save_state({"current": "3.0.1", "previous": "3.0.0"})
        deployment.rollback()

        self.assertEqual(
            launcher.resolve_current_entrypoint(),
            old_entry.resolve(),
        )
        self.assertEqual(deployment.read_state()["current"], "3.0.0")



    def test_launch_applies_pending_activation_before_exec(self):
        events = []
        fake_entrypoint = self.base / "3.0.1" / "app" / "main.py"

        with patch.object(
            launcher,
            "apply_pending_activation",
            side_effect=lambda: events.append("activation"),
        ) as activation:
            with patch.object(
                launcher,
                "resolve_current_entrypoint",
                return_value=fake_entrypoint,
            ):
                with patch.object(
                    launcher.os,
                    "execve",
                    side_effect=lambda *args: events.append("exec"),
                ):
                    launcher.launch_current()

        activation.assert_called_once_with()
        self.assertEqual(events, ["activation", "exec"])

    def test_activation_failure_prevents_application_launch(self):
        with patch.object(
            launcher,
            "apply_pending_activation",
            side_effect=DeploymentError("Fallo simulado."),
        ):
            with patch.object(launcher.os, "execve") as execute:
                with self.assertRaises(DeploymentError):
                    launcher.launch_current()

                execute.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
