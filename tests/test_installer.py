import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater.deployment import DeploymentError
from updater import installer


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.bin_dir = self.root / "bin"
        self.version_dir = self.root / "version"
        updater_dir = self.version_dir / "updater"
        updater_dir.mkdir(parents=True)
        self.source = updater_dir / "launcher_entry.py"
        self.source.write_text(
            "#!/usr/bin/env python3\nprint('XCB')\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def fake_install(self, *args):
        return {
            "version": "3.0.1",
            "directory": str(self.version_dir),
            "status": "scheduled",
        }

    def _install_patches(self, system="linux"):
        return (
            patch.object(
                installer, "read_state",
                return_value={"current": None, "previous": None},
            ),
            patch.object(
                installer, "install_verified_package",
                side_effect=self.fake_install,
            ),
            patch.object(
                installer, "apply_pending_activation",
                return_value={"current": "3.0.1", "previous": None},
            ),
            patch.object(installer.sys, "platform", system),
        )

    def test_initial_install_creates_launcher(self):
        patches = self._install_patches()
        with patches[0], patches[1], patches[2], patches[3]:
            result = installer.install_initial_package(
                b"manifest", "signature", "archive", self.bin_dir
            )

        launcher = self.bin_dir / "xcb-password-manager"
        self.assertTrue(launcher.is_file())
        self.assertTrue(launcher.stat().st_mode & 0o111)
        self.assertEqual(result["status"], "installed")
        self.assertEqual(result["version"], "3.0.1")

    def test_refuses_existing_installation(self):
        with patch.object(
            installer, "read_state",
            return_value={"current": "3.0.0", "previous": None},
        ):
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive", self.bin_dir
                )

    def test_refuses_existing_launcher(self):
        self.bin_dir.mkdir()
        launcher = self.bin_dir / "xcb-password-manager"
        launcher.write_text("existing", encoding="utf-8")

        with (
            patch.object(
                installer, "read_state",
                return_value={"current": None},
            ),
            patch.object(
                installer, "install_verified_package",
                side_effect=self.fake_install,
            ),
        ):
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive", self.bin_dir
                )

        self.assertEqual(launcher.read_text(encoding="utf-8"), "existing")

    def test_failed_activation_removes_new_launcher(self):
        with (
            patch.object(
                installer, "read_state",
                return_value={"current": None},
            ),
            patch.object(
                installer, "install_verified_package",
                side_effect=self.fake_install,
            ),
            patch.object(
                installer, "apply_pending_activation",
                side_effect=DeploymentError("activación fallida"),
            ),
        ):
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive", self.bin_dir
                )

        self.assertFalse(
            (self.bin_dir / "xcb-password-manager").exists()
        )

    def test_rejects_relative_bin_directory(self):
        with patch.object(
            installer, "read_state",
            return_value={"current": None},
        ):
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive",
                    Path("relative-bin"),
                )

    def test_windows_refuses_python_script_as_executable(self):
        patches = self._install_patches("win32")
        with patches[0], patches[1], patches[2], patches[3]:
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive", self.bin_dir
                )

        self.assertFalse(
            (self.bin_dir / "xcb-password-manager.exe").exists()
        )

    def test_windows_installs_native_executable(self):
        native = self.version_dir / "updater" / "launcher_entry.exe"
        native.write_bytes(b"test executable")

        patches = self._install_patches("win32")
        with patches[0], patches[1], patches[2], patches[3]:
            result = installer.install_initial_package(
                b"manifest", "signature", "archive", self.bin_dir
            )

        self.assertTrue(
            (self.bin_dir / "xcb-password-manager.exe").is_file()
        )
        self.assertEqual(result["status"], "installed")

    def test_macos_refuses_python_script_as_executable(self):
        patches = self._install_patches("darwin")
        with patches[0], patches[1], patches[2], patches[3]:
            with self.assertRaises(DeploymentError):
                installer.install_initial_package(
                    b"manifest", "signature", "archive", self.bin_dir
                )

        self.assertFalse(
            (self.bin_dir / "xcb-password-manager").exists()
        )

    def test_macos_installs_native_executable(self):
        native = self.version_dir / "updater" / "launcher_entry"
        native.write_bytes(b"test executable")

        patches = self._install_patches("darwin")
        with patches[0], patches[1], patches[2], patches[3]:
            result = installer.install_initial_package(
                b"manifest", "signature", "archive", self.bin_dir
            )

        self.assertTrue(
            (self.bin_dir / "xcb-password-manager").is_file()
        )
        self.assertEqual(result["status"], "installed")

    def test_rejects_unsupported_system(self):
        with self.assertRaises(DeploymentError):
            installer._launcher_details(self.version_dir, "freebsd")


if __name__ == "__main__":
    unittest.main()
