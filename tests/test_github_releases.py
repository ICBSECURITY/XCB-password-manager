import os
import unittest
from unittest.mock import patch

from updater.github_releases import (
    DEFAULT_REPOSITORY,
    GitHubReleaseError,
    release_urls,
    repository,
)


class GitHubReleaseTests(unittest.TestCase):
    def test_builds_github_latest_release_urls(self):
        manifest, signature = release_urls("example/xcb")
        self.assertEqual(
            manifest,
            "https://github.com/example/xcb/releases/latest/download/manifest.json",
        )
        self.assertEqual(
            signature,
            "https://github.com/example/xcb/releases/latest/download/manifest.sig",
        )

    def test_uses_official_repository_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(repository(), DEFAULT_REPOSITORY)
            self.assertEqual(
                release_urls()[0],
                "https://github.com/ICBSECURITY/XCB-PASSWORD-MANAGER/releases/latest/download/manifest.json",
            )

    def test_environment_overrides_default_repository(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "example/xcb"}, clear=True):
            self.assertEqual(repository(), "example/xcb")

    def test_explicit_repository_overrides_environment(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "example/other"}):
            self.assertEqual(repository("example/xcb"), "example/xcb")

    def test_rejects_invalid_repository(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "https://github.com/example/xcb"}):
            with self.assertRaises(GitHubReleaseError):
                repository()

    def test_rejects_invalid_explicit_repository(self):
        with self.assertRaises(GitHubReleaseError):
            release_urls("https://github.com/example/xcb")


if __name__ == "__main__":
    unittest.main()
