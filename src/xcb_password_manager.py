
import atexit
import os
import json
import secrets
import string
import getpass
import subprocess
import threading
import time
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.exceptions import InvalidTag


VAULT = Path.home() / ".local/share/xcb-password-manager/vault.bin"
MAGIC = b"XCB1"
CLIPBOARD_TIMEOUT = 30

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


def add_credential(data, master_password):
    service = input("Servicio: ").strip()
    username = input("Usuario: ").strip()
    password = getpass.getpass("Contraseña del servicio: ")

    if not service or not username or not password:
        print("Todos los campos son obligatorios.")
        return

    data.append({
        "service": service,
        "username": username,
        "password": password
    })

    save_vault(data, master_password)
    print("Credencial guardada y cifrada.")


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
            "¿Quieres mostrar la contraseña? (s/n): "
        ).strip().lower()

        if show == "s":
            print("Contraseña:", item["password"])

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

        removed = data.pop(index)
        save_vault(data, master_password)

        print("Credencial eliminada:", removed["service"])
 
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


def main():
    print("\n=== XCB PASSWORD MANAGER 3.0 ===")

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
0. Salir
""")

        option = input("XCB > ").strip()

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

        elif option == "0":
            print("Cerrando XCB Password Manager.")
            break

        else:
            print("Opción no válida.")


if __name__ == "__main__":
    main()
