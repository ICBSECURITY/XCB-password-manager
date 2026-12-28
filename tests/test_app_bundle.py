import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import app_bundle


class AppBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / "src"
        self.updater = self.base / "updater"
        self.keys = self.updater / "keys"
        self.build = self.base / "build"

        self.source.mkdir()
        self.keys.mkdir(parents=True)

        main_code = (
            "APP_VERSION = '3.0.0'\n"
            "def main():\n"
            "    pass\n"
        )
        idle_code = "class IdleLock:\n    pass\n"

        (self.source / "xcb_password_manager_final.py").write_text(
            main_code, encoding="utf-8"
        )
        (self.source / "xcb_idle_lock.py").write_text(
            idle_code, encoding="utf-8"
        )

        for name in app_bundle.RUNTIME_MODULES:
            (self.updater / name).write_text(
                "VALUE = 'test'\n", encoding="utf-8"
            )

        (self.keys / "icb_ed25519_public.pem").write_text(
            "TEST PUBLIC KEY\n", encoding="utf-8"
        )

        self.patches = [
            patch.object(app_bundle, "SOURCE", self.source),
            patch.object(app_bundle, "UPDATER_SOURCE", self.updater),
            patch.object(app_bundle, "PUBLIC_KEY", self.keys / "icb_ed25519_public.pem"),
            patch.object(app_bundle, "BUILD", self.build),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_builds_real_app_and_updater_layout(self):
        result = app_bundle.build_app_bundle("3.0.0")
        self.assertTrue((result["directory"] / "app" / "main.py").is_file())
        self.assertFalse((result["directory"] / "app" / "admin").exists())
        self.assertTrue((result["directory"] / "app" / "xcb_idle_lock.py").is_file())
        self.assertTrue((result["directory"] / "updater" / "launcher.py").is_file())
        self.assertTrue((result["directory"] / "updater" / "paths.py").is_file())
        self.assertTrue(
            (result["directory"] / "updater" / "keys" / "icb_ed25519_public.pem").is_file()
        )
        self.assertTrue((result["directory"] / "requirements.txt").is_file())
        self.assertTrue(result["archive"].is_file())
        self.assertEqual(len(result["sha256"]), 64)

    def test_archive_contains_runtime_modules_and_public_key(self):
        result = app_bundle.build_app_bundle("3.0.0")
        with tarfile.open(result["archive"], "r:gz") as bundle:
            names = set(bundle.getnames())

        self.assertIn("updater/launcher.py", names)
        self.assertIn("updater/verifier.py", names)
        self.assertIn("updater/keys/icb_ed25519_public.pem", names)
        self.assertIn("app/main.py", names)

    def test_private_key_is_never_included(self):
        result = app_bundle.build_app_bundle("3.0.0")
        with tarfile.open(result["archive"], "r:gz") as bundle:
            names = bundle.getnames()

        self.assertFalse(any("private" in name.lower() for name in names))
        self.assertFalse(any("publisher" in name.lower() for name in names))

    def test_rejects_invalid_version(self):
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("../bad")

    def test_does_not_overwrite_existing_build(self):
        existing = self.build / "3.0.0"
        existing.mkdir(parents=True)
        marker = existing / "keep.txt"
        marker.write_text("keep")
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("3.0.0")
        self.assertEqual(marker.read_text(), "keep")

    def test_rejects_missing_source(self):
        (self.source / "xcb_idle_lock.py").unlink()
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("3.0.0")

    def test_rejects_mismatched_embedded_version(self):
        main = self.source / "xcb_password_manager_final.py"
        main.write_text(
            "APP_VERSION = '2.9.0'\ndef main():\n    pass\n",
            encoding="utf-8",
        )
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("3.0.0")

    def test_rejects_missing_runtime_module(self):
        (self.updater / "launcher.py").unlink()
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("3.0.0")

    def test_rejects_missing_public_key(self):
        (self.keys / "icb_ed25519_public.pem").unlink()
        with self.assertRaises(app_bundle.BundleError):
            app_bundle.build_app_bundle("3.0.0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
