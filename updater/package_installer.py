import re
import shutil
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from updater.deployment import VERSIONS, DeploymentError

MAX_FILES = 1000
MAX_FILE_SIZE = 50 * 1024 * 1024
MAX_TOTAL_SIZE = 200 * 1024 * 1024


def prepare_package(archive, version):
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise DeploymentError("Versión no válida.")

    archive = Path(archive)
    if archive.is_symlink() or not archive.is_file():
        raise DeploymentError("Paquete no válido.")

    VERSIONS.mkdir(parents=True, exist_ok=True)
    destination = VERSIONS / version

    if destination.exists() or destination.is_symlink():
        raise DeploymentError("La versión ya existe.")

    temporary = Path(tempfile.mkdtemp(prefix=".install-", dir=VERSIONS))
    seen = set()
    total_size = 0

    try:
        with tarfile.open(archive, "r:gz") as bundle:
            members = bundle.getmembers()

            if not members or len(members) > MAX_FILES:
                raise DeploymentError("Número de archivos no permitido.")

            for member in members:
                name = member.name
                relative = PurePosixPath(name)

                if (
                    not name
                    or "\\" in name
                    or relative.is_absolute()
                    or any(part in ("", ".", "..") for part in relative.parts)
                    or not (member.isdir() or member.isfile())
                ):
                    raise DeploymentError("Ruta o tipo de archivo no permitido.")

                normalized = relative.as_posix()
                if normalized in seen:
                    raise DeploymentError("El paquete contiene rutas duplicadas.")
                seen.add(normalized)

                target = temporary.joinpath(*relative.parts)

                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    target.chmod(0o700)
                    continue

                if member.size < 0 or member.size > MAX_FILE_SIZE:
                    raise DeploymentError("Archivo demasiado grande.")

                total_size += member.size
                if total_size > MAX_TOTAL_SIZE:
                    raise DeploymentError("Paquete demasiado grande.")

                target.parent.mkdir(parents=True, exist_ok=True)

                if not target.parent.resolve().is_relative_to(temporary.resolve()):
                    raise DeploymentError("Ruta fuera del directorio de instalación.")

                source = bundle.extractfile(member)
                if source is None:
                    raise DeploymentError("No se pudo leer un archivo del paquete.")

                content = source.read(member.size + 1)
                if len(content) != member.size:
                    raise DeploymentError("Contenido de archivo incompleto.")

                with target.open("xb") as output:
                    output.write(content)

                target.chmod(0o600)

        if not any(temporary.iterdir()):
            raise DeploymentError("El paquete está vacío.")

        app_dir = temporary / "app"
        entrypoint = app_dir / "main.py"
        if app_dir.is_symlink() or not app_dir.is_dir():
            raise DeploymentError("El directorio app no es válido o es un enlace simbólico.")
        if entrypoint.is_symlink() or not entrypoint.is_file():
            raise DeploymentError("El paquete no contiene app/main.py válido.")

        temporary.rename(destination)
        return destination

    except (tarfile.TarError, OSError) as error:
        raise DeploymentError("No se pudo preparar el paquete.") from error
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
