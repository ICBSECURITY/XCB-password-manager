"""Detección de Releases de GitHub, incluidas las versiones preliminares."""

import json
import os
import re
import urllib.request
from urllib.parse import quote

from updater.client import check_update
from updater.verifier import UpdateVerificationError

DEFAULT_REPOSITORY = "ICBSECURITY/XCB-PASSWORD-MANAGER"
GITHUB_API = "https://api.github.com"


class GitHubReleaseError(RuntimeError):
    pass


def repository(repo=None):
    value = (
        repo or os.environ.get("XCB_UPDATE_REPOSITORY")
        or DEFAULT_REPOSITORY
    ).strip()

    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value):
        raise GitHubReleaseError(
            "El repositorio debe tener el formato propietario/repositorio."
        )
    return value


def latest_release_tag(repo=None):
    """Obtiene la Release publicada más reciente, incluidas las prerelease."""
    repo = repository(repo)
    url = f"{GITHUB_API}/repos/{quote(repo, safe='/')}/releases?per_page=20"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ICB-XCB-Updater/3.0",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            releases = json.loads(response.read(1024 * 1024).decode("utf-8"))
    except Exception as error:
        raise GitHubReleaseError(
            f"No se pudo consultar la lista de Releases de GitHub: {error}"
        ) from error

    if not isinstance(releases, list):
        raise GitHubReleaseError("GitHub devolvió una lista de Releases no válida.")

    for release in releases:
        if not isinstance(release, dict) or release.get("draft"):
            continue

        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag.strip():
            continue

        assets = release.get("assets", [])
        names = {
            asset.get("name")
            for asset in assets
            if isinstance(asset, dict)
        }

        if {"manifest.json", "manifest.sig"}.issubset(names):
            return tag

    raise GitHubReleaseError(
        "No se encontró una Release publicada que contenga "
        "manifest.json y manifest.sig."
    )


def release_urls(repo=None, tag=None):
    repo = repository(repo)

    if tag is None:
        base = (
            "https://github.com/"
            + quote(repo, safe="/")
            + "/releases/latest/download/"
        )
    else:
        if not isinstance(tag, str) or not tag.strip():
            raise GitHubReleaseError("Etiqueta de Release no válida.")
        base = (
            "https://github.com/"
            + quote(repo, safe="/")
            + "/releases/download/"
            + quote(tag.strip(), safe="")
            + "/"
        )

    return base + "manifest.json", base + "manifest.sig"


def check_github_release(repo=None):
    try:
        tag = latest_release_tag(repo)
        manifest_url, signature_url = release_urls(repo, tag)
        return check_update(manifest_url, signature_url)
    except GitHubReleaseError:
        raise
    except (OSError, ValueError, UpdateVerificationError) as error:
        raise GitHubReleaseError(str(error)) from error
