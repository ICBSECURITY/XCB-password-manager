import argparse
import sys
from pathlib import Path

from updater.deployment import DeploymentError
from updater.installer import install_initial_package


def main():
    parser = argparse.ArgumentParser(
        description="Instalador inicial de XCB Password Manager."
    )
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--signature", required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--bin-dir")

    args = parser.parse_args()

    try:
        result = install_initial_package(
            Path(args.manifest).read_bytes(),
            Path(args.signature).read_text(encoding="ascii").strip(),
            args.archive,
            args.bin_dir,
        )
    except (OSError, ValueError, DeploymentError) as error:
        print(f"Instalación rechazada: {error}", file=sys.stderr)
        return 1

    print("XCB Password Manager instalado.")
    print(f"Versión: {result['version']}")
    print(f"Lanzador: {result['launcher']}")
    print("Estado: instalación inicial completada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
