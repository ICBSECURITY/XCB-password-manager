import os
import re
from urllib.parse import quote

from updater.client import check_update
from updater.verifier import UpdateVerificationError

DEFAULT_REPOSITORY = "ICBSECURITY/XCB-PASSWORD-MANAGER"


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


def release_urls(repo=None):
    owner, name = repository(repo).split("/", 1)
    base = (
        "https://github.com/"
        + quote(owner, safe="")
        + "/"
        + quote(name, safe="")
        + "/releases/latest/download/"
    )
    return base + "manifest.json", base + "manifest.sig"


def check_github_release(repo=None):
    manifest_url, signature_url = release_urls(repo)
    try:
        return check_update(manifest_url, signature_url)
    except (OSError, ValueError, UpdateVerificationError) as error:
        raise GitHubReleaseError(str(error)) from error
