import sys

import atexit
import os
import json
import secrets
import string
import getpass
import subprocess
import threading
import time
from xcb_idle_lock import IdleSession
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.exceptions import InvalidTag


def get_vault_path():
    override = os.environ.get("XCB_DATA_HOME")
    if override:
        base = Path(override).expanduser()
        if not base.is_absolute():
            raise RuntimeError("XCB_DATA_HOME debe ser una ruta absoluta.")
        return base / "vault.bin"

    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        base = Path(xdg).expanduser()
        if not base.is_absolute():
            raise RuntimeError("XDG_DATA_HOME debe ser una ruta absoluta.")
    else:
        base = Path.home() / ".local" / "share"

    return base / "xcb-password-manager" / "vault.bin"


VAULT = get_vault_path()
MAGIC = b"XCB1"
CLIPBOARD_TIMEOUT = 30
APP_VERSION = "3.0.1"

WALLET_NAME = "XCB Password Manager"
WALLET_FOLDER = "Passwords"
WALLET_ENTRY = "XCB_MASTER_PASSWORD"


def derive_key(password, salt):
    kdf = Scrypt(
        salt=salt,
        length=32,
        n=2**15,
        r=8,
        p=1
    )
    return kdf.derive(password.encode("utf-8"))


def save_vault(data, password):
    VAULT.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(VAULT.parent, 0o700)

    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)

    key = derive_key(password, salt)
    aes = AESGCM(key)

    plaintext = json.dumps(data).encode("utf-8")
    ciphertext = aes.encrypt(nonce, plaintext, None)

    content = MAGIC + salt + nonce + ciphertext
    temp = VAULT.with_suffix(".tmp")

    try:
        fd = os.open(
            temp,
            os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
            0o600
        )
        with os.fdopen(fd, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temp, VAULT)
        os.chmod(VAULT, 0o600)

    finally:
        if temp.exists():
            temp.unlink()


def load_vault(password):
    content = VAULT.read_bytes()

    if len(content) < 48 or content[:4] != MAGIC:
        raise ValueError("Formato de almacén no válido.")

    salt = content[4:20]
    nonce = content[20:32]
    ciphertext = content[32:]

    key = derive_key(password, salt)
    aes = AESGCM(key)

    plaintext = aes.decrypt(nonce, ciphertext, None)
    data = json.loads(plaintext.decode("utf-8"))

    if not isinstance(data, list):
        raise ValueError("Contenido del almacén no válido.")

    return data


def create_vault():
    print("\n=== CREAR NUEVO ALMACÉN ===")

    while True:
        password = getpass.getpass("Nueva contraseña maestra: ")

        if len(password) < 14:
            print("Debe tener al menos 14 caracteres.")
            continue

        confirmation = getpass.getpass("Repite la contraseña maestra: ")

        if password != confirmation:
            print("Las contraseñas no coinciden.")
            continue

        save_vault([], password)
        print("Nuevo almacén creado y cifrado.")
        return password


def generate_password():
    try:
        length = int(input("Longitud (20-128): "))

        if not 20 <= length <= 128:
            print("Longitud no válida.")
            return

        alphabet = string.ascii_letters + string.digits + "!@#$%&*_-+="

        password = "".join(
            secrets.choice(alphabet)
            for _ in range(length)
        )

        print("\nContraseña generada:")
        print(password)

    except ValueError:
        print("Introduce un número válido.")


def save_credential_to_kwallet(service, username, password):
    import json

    try:
        wallet, handle = _kwallet_context()

        wallet.createFolder(
            handle, WALLET_FOLDER, "XCB Password Manager"
        )

        entry = f"{service} — {username}"
        payload = json.dumps({
            "service": service,
            "username": username,
            "password": password
        }, ensure_ascii=False)

        exists = bool(wallet.hasEntry(
            handle, WALLET_FOLDER, entry,
            "XCB Password Manager"
        ))

        if exists:
            confirm = input(
                f"La credencial {entry} ya existe en KWallet. "
                "¿Quieres sustituirla? (s/n): "
            ).strip().lower()

            if confirm != "s":
                print("KWallet: no se modificó la entrada existente.")
                return False

        result = int(wallet.writePassword(
            handle, WALLET_FOLDER, entry, payload,
            "XCB Password Manager"
        ))

        if result != 0:
            print("KWallet: no confirmó el almacenamiento.")
            return False

        check = str(wallet.readPassword(
            handle, WALLET_FOLDER, entry,
            "XCB Password Manager"
        ))

        if check != payload:
            print("KWallet: no se pudo verificar la entrada.")
            return False

        print("KWallet: credencial guardada y verificada.")
        return True

    except Exception as error:
        print("Error de KWallet:", type(error).__name__)
        return False


def add_credential(data, master_password):
    service = input("Servicio: ").strip()
    username = input("Usuario: ").strip()
    password = getpass.getpass("Contraseña del servicio: ")

    if not service or not username or not password:
        print("Todos los campos son obligatorios.")
        return

    credential = {
        "service": service,
        "username": username,
        "password": password
    }

    data.append(credential)

    try:
        save_vault(data, master_password)
    except Exception:
        data.pop()
        print("No se pudo guardar en el almacén cifrado.")
        return

    print("Credencial guardada y cifrada en vault.bin.")

    if save_credential_to_kwallet(service, username, password):
        print("Almacenamiento completado en ambos sistemas.")
    else:
        print("ATENCIÓN: está guardada en vault.bin, "
              "pero no se confirmó el guardado en KWallet.")



def edit_credential(data, master_password):
    """Actualiza una credencial existente en la bóveda cifrada."""
    if not data:
        print("No hay credenciales guardadas.")
        return

    list_credentials(data)

    try:
        index = int(input("Número de credencial que deseas editar: ")) - 1
        if not 0 <= index < len(data):
            print("Número no válido.")
            return

        original = data[index]
        new_password = getpass.getpass("Nueva contraseña del servicio: ")
        if not new_password:
            print("La contraseña no puede estar vacía.")
            return

        confirmation = getpass.getpass("Repite la nueva contraseña: ")
        if new_password != confirmation:
            print("Las contraseñas no coinciden. No se realizó ningún cambio.")
            return

        new_data = [dict(item) for item in data]
        new_data[index]["password"] = new_password

        try:
            save_vault(new_data, master_password)
        except Exception as error:
            print("No se pudo actualizar la bóveda:", type(error).__name__)
            print("La credencial original se conserva.")
            return

        data[:] = new_data
        print("Contraseña actualizada en la bóveda cifrada.")

        if save_credential_to_kwallet(
            original["service"], original["username"], new_password
        ):
            print("KWallet confirmó la actualización.")
        else:
            print("AVISO: KWallet no confirmó la sincronización.")

    except (ValueError, IndexError):
        print("Número de credencial no válido.")

def list_credentials(data):
    if not data:
        print("No hay credenciales guardadas.")
        return

    for i, item in enumerate(data, 1):
        print(
            f"{i}. {item['service']} - {item['username']}"
        )


def consult_credential(data):
    if not data:
        print("No hay credenciales guardadas.")
        return

    list_credentials(data)

    try:
        index = int(input("Número de credencial: ")) - 1
        item = data[index]

        print("\nServicio:", item["service"])
        print("Usuario:", item["username"])
        print("Contraseña: ********")

        show = input(
            "¿Quieres copiar la contraseña al portapapeles? (s/n): "
        ).strip().lower()

        if show == "s":
            copy_password(item["password"])

    except (ValueError, IndexError):
        print("Número no válido.")


def clear_clipboard_after(secret, wait=True):
    if wait:
        time.sleep(CLIPBOARD_TIMEOUT)

    try:
        current = subprocess.run(
            ["wl-paste", "--no-newline"],
            capture_output=True,
            timeout=5
        )

        if current.returncode != 0:
            return

        if current.stdout != secret.encode("utf-8"):
            return

        history = subprocess.run(
            [
                "qdbus6",
                "org.kde.klipper",
                "/klipper",
                "org.kde.klipper.klipper.clearClipboardHistory"
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        if history.returncode != 0:
            print("\nNo se pudo limpiar el historial de Klipper.")
            return

        subprocess.run(
            ["wl-copy", "--clear"],
            check=True,
            timeout=5
        )

        time.sleep(1)

        verify = subprocess.run(
            ["wl-paste", "--no-newline"],
            capture_output=True,
            timeout=5
        )

        if not verify.stdout and verify.returncode in (0, 1):
            print("\nPortapapeles e historial de Klipper limpiados y verificados.")
        else:
            print("\nAdvertencia: no se pudo verificar el vaciado del portapapeles.")

    except (OSError, subprocess.SubprocessError):
        print("\nNo se pudo completar la limpieza del portapapeles.")


def copy_password(secret):
    try:
        subprocess.run(
            ["wl-copy"],
            input=secret.encode("utf-8"),
            check=True,
            timeout=5
        )

        threading.Thread(
            target=clear_clipboard_after,
            args=(secret,),
            daemon=True
        ).start()

        atexit.register(clear_clipboard_after, secret, False)

        print("Contraseña copiada.")
        print(f"Limpieza programada para dentro de {CLIPBOARD_TIMEOUT} segundos.")

    except (OSError, subprocess.SubprocessError):
        print("Error al copiar la contraseña.")


def copy_credential(data):
    if not data:
        print("No hay credenciales guardadas.")
        return

    list_credentials(data)

    try:
        index = int(input("Número de credencial: ")) - 1
        item = data[index]
        copy_password(item["password"])

    except (ValueError, IndexError):
        print("Número no válido.")


def remove_credential_from_kwallet(service, username):
    try:
        wallet, handle = _kwallet_context()
        entry = f"{service} — {username}"

        exists = bool(wallet.hasEntry(
            handle, WALLET_FOLDER, entry,
            "XCB Password Manager"
        ))

        if not exists:
            print("KWallet: la entrada ya no existe.")
            return True

        result = int(wallet.removeEntry(
            handle, WALLET_FOLDER, entry,
            "XCB Password Manager"
        ))

        if result == 0:
            print("KWallet: credencial eliminada.")
            return True

        print("KWallet no confirmó la eliminación.")
        return False

    except Exception as error:
        print("Error de KWallet:", type(error).__name__)
        return False


def delete_credential(data, master_password):
    if not data:
        print("No hay credenciales guardadas.")
        return

    list_credentials(data)

    try:
        index = int(input("Número de credencial: ")) - 1
        item = data[index]

        confirm = input(
            f"¿Eliminar {item['service']}? (s/n): "
        ).strip().lower()

        if confirm != "s":
            print("Eliminación cancelada.")
            return

        new_data = data.copy()
        removed = new_data.pop(index)

        try:
            save_vault(new_data, master_password)
        except Exception as error:
            print("No se pudo actualizar vault.bin:",
                  type(error).__name__)
            print("La credencial no se ha eliminado.")
            return

        data[:] = new_data
        print("Credencial eliminada de vault.bin:",
              removed["service"])

        if remove_credential_from_kwallet(
            removed["service"], removed["username"]
        ):
            print("Eliminación completada en ambos almacenes.")
        else:
            print("ATENCIÓN: se eliminó de vault.bin, pero "
                  "la entrada de KWallet puede seguir existiendo.")

    except (ValueError, IndexError):
        print("Número no válido.")


def _kwallet_context():
    import dbus

    bus = dbus.SessionBus()
    candidates = [
        ("org.kde.kwalletd6", "/modules/kwalletd6"),
        ("org.kde.kwalletd5", "/modules/kwalletd5"),
    ]

    for service, path in candidates:
        try:
            obj = bus.get_object(service, path)
            wallet = dbus.Interface(obj, "org.kde.KWallet")

            if not wallet.isEnabled():
                continue

            wallets = [str(name) for name in wallet.wallets()]

            if WALLET_NAME in wallets:
                wallet_name = WALLET_NAME
            elif "kdewallet" in wallets:
                wallet_name = "kdewallet"
            else:
                continue

            handle = int(wallet.open(
                wallet_name, dbus.Int64(0), "XCB Password Manager"
            ))

            if handle < 0:
                raise RuntimeError("KWallet rechazó la apertura.")

            return wallet, handle

        except dbus.DBusException:
            continue

    raise RuntimeError("No se pudo conectar o abrir una cartera KWallet.")


def open_xcb_wallet():
    wallet, handle = _kwallet_context()
    return handle


def save_master_to_wallet(password):
    try:
        wallet, handle = _kwallet_context()

        wallet.createFolder(
            handle, WALLET_FOLDER, "XCB Password Manager"
        )

        exists = bool(wallet.hasEntry(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            "XCB Password Manager"
        ))

        if exists:
            confirm = input(
                "Ya existe una contraseña maestra en KWallet. "
                "¿Deseas sustituirla? (s/n): "
            ).strip().lower()

            if confirm != "s":
                print("Operación cancelada. No se modificó KWallet.")
                return

        result = int(wallet.writePassword(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            password, "XCB Password Manager"
        ))

        if result != 0:
            print("No se pudo guardar la contraseña en KWallet.")
            return

        check = str(wallet.readPassword(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            "XCB Password Manager"
        ))

        if check == password:
            print("Contraseña maestra guardada y verificada en KWallet.")
        else:
            print("La escritura se realizó, pero no se pudo verificar.")

    except Exception as error:
        print("Error de KWallet:", type(error).__name__)

def get_master_from_wallet():
    try:
        wallet, handle = _kwallet_context()

        password = str(wallet.readPassword(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            "XCB Password Manager"
        ))

        return password or None

    except Exception:
        return None


def remove_master_from_wallet():
    try:
        wallet, handle = _kwallet_context()

        exists = bool(wallet.hasEntry(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            "XCB Password Manager"
        ))

        if not exists:
            print("No existe una contraseña maestra guardada.")
            return True

        result = int(wallet.removeEntry(
            handle, WALLET_FOLDER, WALLET_ENTRY,
            "XCB Password Manager"
        ))

        if result == 0:
            print("Entrada maestra eliminada de KWallet.")
            return True

        print("KWallet no confirmó la eliminación.")
        return False

    except Exception as error:
        print("Error de KWallet:", str(error))
        return False


def reveal_master_from_wallet():
    if get_master_from_wallet() is None:
        print("No hay contraseña guardada o KWallet no está disponible.")
    else:
        print("La contraseña maestra está guardada en KWallet.")
        print("Por seguridad, no se mostrará en pantalla.")




def run_xcb_update():
    """Comprueba e instala una actualización firmada."""
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    try:
        from updater.update_installer import update_from_github
        result = update_from_github()
        if result["status"] == "up_to_date":
            print("XCB ya está actualizado:", result["version"])
        else:
            print("Actualización verificada:", result["version"])
            print(result["message"])
    except Exception as error:
        print("No se pudo actualizar XCB:", error)

def main():
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        if command == "version":
            print(f"XCB Password Manager {APP_VERSION}")
            return 0
        if command == "help":
            print("Comandos: help, version, lock, update, quit")
            return 0
        print("Uso: xcb-password-manager [version|help]")
        return 2
    print(f"\n=== XCB PASSWORD MANAGER {APP_VERSION} ===")

    if VAULT.exists():
        choice = input(
            "¿Recuperar contraseña desde KWallet? (s/n): "
        ).strip().lower()

        password = get_master_from_wallet() if choice == "s" else None

        if password is None:
            password = getpass.getpass("Contraseña maestra: ")

        try:
            data = load_vault(password)

        except InvalidTag:
            print("Contraseña maestra incorrecta.")
            return

        except (ValueError, OSError, json.JSONDecodeError):
            print("No se pudo abrir el almacén.")
            return

    else:
        password = create_vault()
        data = []

    def verify_master_password(candidate):
        try:
            load_vault(candidate)
            return True
        except Exception:
            return False

    idle_session = IdleSession(verify_master_password)
    idle_session.install()

    try:
        while True:
            print("""
    1. Generar contraseña
    2. Guardar credencial
    3. Listar servicios
    4. Consultar contraseña
    5. Eliminar credencial
    6. Copiar contraseña
    7. Guardar contraseña maestra en KWallet
    8. Revelar contraseña maestra desde KWallet
    9. Editar credencial
    Comandos: help | version | lock | update | quit
    0. Salir
    """)

            option = input("XCB > ").strip()

            command = option.lower()

            if command in ("quit", "exit"):
                option = "0"
            elif command == "help":
                print("Comandos: help, version, lock, update, quit")
                print("También puedes utilizar las opciones numéricas.")
                continue
            elif command == "version":
                print(f"XCB Password Manager {APP_VERSION}")
                continue
            elif command == "lock":
                idle_session.force_lock()
                continue
            elif command == "update":
                run_xcb_update()
            if option == "1":
                generate_password()

            elif option == "2":
                add_credential(data, password)

            elif option == "3":
                list_credentials(data)

            elif option == "4":
                consult_credential(data)

            elif option == "5":
                delete_credential(data, password)

            elif option == "6":
                copy_credential(data)

            elif option == "7":
                save_master_to_wallet(password)

            elif option == "8":
                reveal_master_from_wallet()

            elif option == "9":
                edit_credential(data, password)

            elif option == "0":
                print("Cerrando XCB Password Manager.")
                break

            else:
                print("Opción no válida.")
    finally:
        idle_session.uninstall()


if __name__ == "__main__":
    main()
