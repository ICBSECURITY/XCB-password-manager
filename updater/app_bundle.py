import ast
import hashlib
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
UPDATER_SOURCE = ROOT / "updater"
PUBLIC_KEY = UPDATER_SOURCE / "keys" / "icb_ed25519_public.pem"
BUILD = ROOT / "release" / "build"

RUNTIME_MODULES = (
    "install_cli.py",
    "github_releases.py",
    "update_cli.py",
    "update_installer.py",
    "installer.py",
    "platforms.py",
    "launcher_entry.py",
    "client.py",
    "deployment.py",
    "install_flow.py",
    "launcher.py",
    "package_installer.py",
    "paths.py",
    "startup.py",
    "verifier.py",
)

class BundleError(Exception):
    pass


def build_app_bundle(version):
    import re

    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise BundleError("Versión no válida.")

    main_source = SOURCE / "xcb_password_manager_final.py"
    idle_source = SOURCE / "xcb_idle_lock.py"

    for path in (main_source, idle_source):
        if path.is_symlink() or not path.is_file():
            raise BundleError(f"Falta un archivo de código válido: {path.name}")

    if PUBLIC_KEY.is_symlink() or not PUBLIC_KEY.is_file():
        raise BundleError("Falta la clave pública de verificación.")

    runtime_sources = [UPDATER_SOURCE / name for name in RUNTIME_MODULES]
    for path in runtime_sources:
        if path.is_symlink() or not path.is_file():
            raise BundleError(f"Falta un módulo del actualizador: {path.name}")

    try:
        tree = ast.parse(main_source.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeError) as error:
        raise BundleError("El programa principal no es Python válido.") from error

    embedded_version = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id == "APP_VERSION"
                   for target in node.targets):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    embedded_version = node.value.value
                    break

    if embedded_version != version:
        raise BundleError(
            f"Versión interna ({embedded_version}) distinta de la solicitada ({version})."
        )

    destination = BUILD / version
    if destination.exists() or destination.is_symlink():
        raise BundleError("El destino ya existe; no se sobrescribirá.")

    archive = BUILD / f"xcb-password-manager-{version}-source.tar.gz"
    if archive.exists() or archive.is_symlink():
        raise BundleError("El archivo de paquete ya existe.")

    app_dir = destination / "app"
    updater_dir = destination / "updater"
    keys_dir = updater_dir / "keys"

    try:
        app_dir.mkdir(parents=True, mode=0o700)
        keys_dir.mkdir(parents=True, mode=0o700)

        shutil.copy2(main_source, app_dir / "main.py")
        shutil.copy2(idle_source, app_dir / "xcb_idle_lock.py")

        for source in runtime_sources:
            shutil.copy2(source, updater_dir / source.name)

        shutil.copy2(PUBLIC_KEY, keys_dir / PUBLIC_KEY.name)

        (updater_dir / "__init__.py").write_text("", encoding="utf-8")
        (destination / "requirements.txt").write_text(
            "cryptography>=41.0\n",
            encoding="utf-8",
        )
        (destination / "SYSTEM-DEPENDENCIES.txt").write_text(
            "Python 3.10 o posterior.\n"
            "Paquete Python: cryptography.\n"
            "La integración opcional con KWallet requiere las dependencias "
            "D-Bus correspondientes de la distribución.\n",
            encoding="utf-8",
        )

        for file in destination.rglob("*"):
            if file.is_symlink():
                raise BundleError("No se permiten enlaces simbólicos en el paquete.")
            if file.is_file():
                file.chmod(0o600)
                if file.suffix == ".py":
                    compile(file.read_text(encoding="utf-8"), str(file), "exec")
            elif file.is_dir():
                file.chmod(0o700)

        with tarfile.open(archive, "w:gz") as bundle:
            for file in sorted(destination.rglob("*")):
                if file.is_file():
                    bundle.add(file, arcname=file.relative_to(destination))

        return {
            "version": version,
            "directory": destination,
            "archive": archive,
            "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "size": archive.stat().st_size,
        }

    except Exception:
        if destination.exists() and not destination.is_symlink():
            shutil.rmtree(destination)
        if archive.exists() and not archive.is_symlink():
            archive.unlink()
        raise
