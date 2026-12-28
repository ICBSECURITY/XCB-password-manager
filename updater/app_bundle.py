import ast
import hashlib
import re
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
    "platform_info.py",
    "platform_paths.py",
    "system_dependencies.py",
    "launcher_entry.py",
    "client.py",
    "deployment.py",
    "install_flow.py",
    "launcher.py",
    "package_installer.py",
    "paths.py",
    "startup.py",
    "verifier.py",
    "gui_worker.py",
)


class BundleError(Exception):
    pass


def _copy_python_tree(source, destination):
    if source.is_symlink() or not source.is_dir():
        raise BundleError("La carpeta de la GUI no es válida.")

    for item in sorted(source.rglob("*")):
        if item.is_symlink():
            raise BundleError("La GUI contiene un enlace simbólico.")

        if not item.is_file() or item.suffix != ".py":
            continue

        relative = item.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)

        try:
            compile(
                item.read_text(encoding="utf-8"),
                str(item),
                "exec",
            )
        except (SyntaxError, UnicodeError) as error:
            raise BundleError(
                f"Módulo GUI no válido: {relative}"
            ) from error

        shutil.copy2(item, target)


def build_app_bundle(version):
    if not isinstance(version, str) or not re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+", version
    ):
        raise BundleError("Versión no válida.")

    # El núcleo actual tiene prioridad. El archivo antiguo solo sirve
    # como alternativa para pruebas que no crean el núcleo actual.
    main_source = SOURCE / "xcb_password_manager.py"
    if not main_source.is_file():
        main_source = SOURCE / "xcb_password_manager_final.py"

    idle_source = SOURCE / "xcb_idle_lock.py"

    for path in (main_source, idle_source):
        if path.is_symlink() or not path.is_file():
            raise BundleError(
                f"Falta un archivo de código válido: {path.name}"
            )

    if PUBLIC_KEY.is_symlink() or not PUBLIC_KEY.is_file():
        raise BundleError("Falta la clave pública de verificación.")

    runtime_sources = [
        UPDATER_SOURCE / name for name in RUNTIME_MODULES
    ]

    for path in runtime_sources:
        if path.is_symlink() or not path.is_file():
            raise BundleError(
                f"Falta un módulo del actualizador: {path.name}"
            )

    try:
        tree = ast.parse(main_source.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeError) as error:
        raise BundleError(
            "El programa principal no es Python válido."
        ) from error

    embedded_version = None

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name)
                and target.id == "APP_VERSION"
                for target in node.targets
            ):
                if (
                    isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                ):
                    embedded_version = node.value.value
                    break

    if embedded_version != version:
        raise BundleError(
            f"Versión interna ({embedded_version}) distinta "
            f"de la solicitada ({version})."
        )

    destination = BUILD / version

    if destination.exists() or destination.is_symlink():
        raise BundleError(
            "El destino ya existe; no se sobrescribirá."
        )

    archive = BUILD / (
        f"xcb-password-manager-{version}-source.tar.gz"
    )

    if archive.exists() or archive.is_symlink():
        raise BundleError("El archivo de paquete ya existe.")

    app_dir = destination / "app"
    updater_dir = destination / "updater"
    keys_dir = updater_dir / "keys"

    try:
        app_dir.mkdir(parents=True, mode=0o700)
        keys_dir.mkdir(parents=True, mode=0o700)

        # Núcleo y bloqueo de sesión.
        shutil.copy2(
            main_source,
            app_dir / main_source.name,
        )
        shutil.copy2(
            idle_source,
            app_dir / "xcb_idle_lock.py",
        )

        # Solo módulos públicos de Premium; XCB Admin no se distribuye.
        for package_name in ("premium",):
            package_source = ROOT / package_name
            if package_source.is_dir():
                _copy_python_tree(
                    package_source,
                    app_dir / package_name,
                )

        # La GUI real se incluye cuando existe en el proyecto.
        gui_source = SOURCE / "gui"
        if gui_source.is_dir():
            _copy_python_tree(
                gui_source,
                app_dir / "gui",
            )

            required_gui = (
                app_dir / "gui" / "__init__.py",
                app_dir / "gui" / "login_window.py",
                app_dir / "gui" / "main_window.py",
                app_dir / "gui" / "translations.py",
            )

            for path in required_gui:
                if not path.is_file():
                    raise BundleError(
                        f"Falta un módulo obligatorio de GUI: {path.name}"
                    )

        # Punto de entrada del lanzador de versiones.
        launcher = '''from pathlib import Path
import sys

APP_DIR = Path(__file__).resolve().parent
VERSION_DIR = APP_DIR.parent
sys.path.insert(0, str(VERSION_DIR))
sys.path.insert(0, str(APP_DIR))

if (APP_DIR / "gui" / "main_window.py").is_file():
    from gui.main_window import main
elif (APP_DIR / "xcb_password_manager_final.py").is_file():
    from xcb_password_manager_final import main
else:
    raise RuntimeError("No se encuentra la interfaz de XCB.")

if __name__ == "__main__":
    raise SystemExit(main())
'''
        (app_dir / "main.py").write_text(
            launcher,
            encoding="utf-8",
        )

        # Actualizador y clave pública.
        for source in runtime_sources:
            shutil.copy2(
                source,
                updater_dir / source.name,
            )

        shutil.copy2(
            PUBLIC_KEY,
            keys_dir / PUBLIC_KEY.name,
        )

        (updater_dir / "__init__.py").write_text(
            "",
            encoding="utf-8",
        )

        (destination / "requirements.txt").write_text(
            "cryptography>=41.0\n"
            "PySide6>=6.8.2\n",
            encoding="utf-8",
        )

        (destination / "SYSTEM-DEPENDENCIES.txt").write_text(
            "Python 3.10 o posterior.\n"
            "Paquetes Python: cryptography y PySide6.\n"
            "KWallet necesita un servicio compatible con KDE y D-Bus.\n"
            "Los paquetes del sistema se comprobarán durante la instalación.\n",
            encoding="utf-8",
        )

        for item in destination.rglob("*"):
            if item.is_symlink():
                raise BundleError(
                    "No se permiten enlaces simbólicos en el paquete."
                )

            if item.is_file():
                if (
                    "private" in item.name.lower()
                    or "publisher" in item.parts
                ):
                    raise BundleError(
                        "Se ha detectado un archivo privado en el paquete."
                    )

                item.chmod(0o600)

                if item.suffix == ".py":
                    compile(
                        item.read_text(encoding="utf-8"),
                        str(item),
                        "exec",
                    )

            elif item.is_dir():
                item.chmod(0o700)

        with tarfile.open(archive, "w:gz") as bundle:
            for item in sorted(destination.rglob("*")):
                if item.is_file():
                    bundle.add(
                        item,
                        arcname=item.relative_to(destination),
                    )

        return {
            "version": version,
            "directory": destination,
            "archive": archive,
            "sha256": hashlib.sha256(
                archive.read_bytes()
            ).hexdigest(),
            "size": archive.stat().st_size,
        }

    except Exception:
        if destination.exists() and not destination.is_symlink():
            shutil.rmtree(destination)

        if archive.exists() and not archive.is_symlink():
            archive.unlink()

        raise
