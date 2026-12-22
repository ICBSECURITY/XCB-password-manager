# XCB Password Manager

Gestor de contraseñas para Parrot OS y Linux Mint.
Almacenamiento cifrado AES-256-GCM.

## Requisitos
- Python 3
- cryptography
- KWallet opcional

## Pruebas
python3 -m unittest discover -s tests -v

## Actualizaciones
El sistema verifica manifiestos Ed25519 y paquetes mediante SHA-256.
Configura XCB_UPDATE_REPOSITORY con propietario/repositorio para consultar GitHub Releases.

## Seguridad
No publiques bóvedas, claves privadas ni contraseñas.
La clave privada de publicación permanece local.
