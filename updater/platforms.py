from pathlib import Path


class PlatformError(RuntimeError):
    pass


def detect_platform(os_release_path="/etc/os-release"):
    path = Path(os_release_path)

    try:
        values = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError as error:
        raise PlatformError("No se pudo identificar la distribución.") from error

    system_id = values.get("ID", "").lower()
    like = values.get("ID_LIKE", "").lower().split()

    if system_id == "parrot":
        return "parrot-linux"

    if system_id in {"linuxmint", "mint"}:
        return "mint-linux"

    if "linuxmint" in like:
        return "mint-linux"

    raise PlatformError(
        f"Distribución no compatible: {system_id or 'desconocida'}"
    )
