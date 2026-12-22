import os
import unittest
from unittest.mock import patch

from updater.github_releases import (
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

    def test_reads_repository_from_environment(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "example/xcb"}):
            self.assertEqual(repository(), "example/xcb")

    def test_rejects_missing_repository(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(GitHubReleaseError):
                repository()

    def test_rejects_invalid_repository(self):
        with patch.dict(os.environ, {"XCB_UPDATE_REPOSITORY": "https://github.com/example/xcb"}):
            with self.assertRaises(GitHubReleaseError):
                repository()

if __name__ == "__main__":
    unittest.main()
