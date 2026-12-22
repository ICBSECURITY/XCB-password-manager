import argparse
import json
import sys

from updater.github_releases import check_github_release, GitHubReleaseError
from updater.client import download_update

def main():
    parser = argparse.ArgumentParser(description="Actualizador XCB")
    parser.add_argument("--repository", help="Propietario/repositorio de GitHub")
    args = parser.parse_args()

    try:
        manifest = check_github_release(args.repository)
        if not manifest:
            print("XCB ya está actualizado.")
            return 0

        archive = download_update(manifest)
        print(json.dumps({
            "status": "downloaded_and_verified",
            "version": manifest["version"],
            "platform": manifest["platform"],
            "archive": str(archive),
        }, indent=2))
        print("Paquete verificado. La instalación requiere el flujo firmado.")
        return 0
    except (GitHubReleaseError, OSError, ValueError, KeyError) as error:
        print(f"XCB updater: {error}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
