import os
import unittest
from unittest.mock import patch

from updater.github_releases import (
    DEFAULT_REPOSITORY,
    GitHubReleaseError,
    release_urls,
    repository,
    _manifest_names,
)


class GitHubReleaseTests(unittest.TestCase):

    def test_builds_platform_specific_urls(self):
        manifest, signature = release_urls(
            "example/xcb",
            platform="parrot-linux",
        )
        self.assertEqual(
            manifest,
            "https://github.com/example/xcb/releases/latest/download/manifest-parrot-linux.json",
        )
        self.assertEqual(
            signature,
            "https://github.com/example/xcb/releases/latest/download/manifest-parrot-linux.sig",
        )

    def test_uses_official_repository_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(repository(), DEFAULT_REPOSITORY)
            self.assertIn("manifest-parrot-linux.json", release_urls()[0])

    def test_environment_overrides_default_repository(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "example/xcb"}, clear=True):
            self.assertEqual(repository(), "example/xcb")

    def test_explicit_repository_overrides_environment(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "example/other"}):
            self.assertEqual(repository("example/xcb"), "example/xcb")

    def test_rejects_invalid_repository(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "https://github.com/example/xcb"}, clear=True):
            with self.assertRaises(GitHubReleaseError):
                repository()

    def test_rejects_invalid_explicit_repository(self):
        with self.assertRaises(GitHubReleaseError):
            release_urls("https://github.com/example/xcb")

    def test_windows_manifest_names(self):
        self.assertEqual(
            _manifest_names("windows-x86_64"),
            ("manifest-windows-x86_64.json", "manifest-windows-x86_64.sig"),
        )

    def test_macos_manifest_names(self):
        self.assertEqual(
            _manifest_names("macos-arm64"),
            ("manifest-macos-arm64.json", "manifest-macos-arm64.sig"),
        )

    def test_rejects_unsupported_platform(self):
        with self.assertRaises(GitHubReleaseError):
            release_urls("example/xcb", platform="android")

    def test_tag_specific_urls(self):
        manifest, signature = release_urls(
            "example/xcb",
            tag="v3.1.0",
            platform="mint-linux",
        )
        self.assertIn("/releases/download/v3.1.0/", manifest)
        self.assertTrue(manifest.endswith("manifest-mint-linux.json"))
        self.assertTrue(signature.endswith("manifest-mint-linux.sig"))


if __name__ == "__main__":
    unittest.main()
