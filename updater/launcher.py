import os
import sys

from updater.deployment import VERSIONS, DeploymentError, read_state, valid_version
from updater.startup import apply_pending_activation


def resolve_current_entrypoint():
    state = read_state()
    version = state.get("current")

    if not valid_version(version):
        raise DeploymentError("No hay una versión activa válida.")

    version_dir = VERSIONS / version
    if version_dir.is_symlink() or not version_dir.is_dir():
        raise DeploymentError("La carpeta de la versión activa no es válida.")

    app_dir = version_dir / "app"
    entrypoint = app_dir / "main.py"
    if app_dir.is_symlink() or not app_dir.is_dir():
        raise DeploymentError("El directorio app no es válido o es un enlace simbólico.")
    if entrypoint.is_symlink() or not entrypoint.is_file():
        raise DeploymentError("No existe el punto de entrada de la versión activa.")

    resolved_dir = version_dir.resolve()
    resolved_entrypoint = entrypoint.resolve()
    if resolved_dir not in resolved_entrypoint.parents:
        raise DeploymentError("El punto de entrada sale de la carpeta de versión.")

    return resolved_entrypoint


def launch_current():
    # Aplicar primero cualquier actualización preparada.
    apply_pending_activation()

    # Solo se abre la versión activa si la activación anterior no ha fallado.
    entrypoint = resolve_current_entrypoint()
    environment = os.environ.copy()
    environment["XCB_APP_VERSION_DIR"] = str(entrypoint.parent.parent)

    os.execve(
        sys.executable,
        [sys.executable, str(entrypoint), *sys.argv[1:]],
        environment,
    )


if __name__ == "__main__":
    launch_current()
