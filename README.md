# XCB Password Manager 3.0.1

Gestor de contraseñas para Parrot OS 7.5 y sistemas Linux compatibles.

## Características
- Cifrado AES-256-GCM.
- Generación y gestión de credenciales.
- Consulta y copia al portapapeles.
- Edición y eliminación de credenciales.
- Bloqueo automático por inactividad.
- Integración opcional con KWallet.
- Actualizaciones verificadas con Ed25519 y SHA-256.

## Requisitos
- Python 3.10 o posterior.
- cryptography.
- KWallet opcional.

## Uso
Iniciar la aplicación:
`~/.local/bin/xcb-password-manager`

Comandos: `help`, `version`, `lock`, `update` y `quit`.

## Pruebas
`.venv/bin/python -m pytest -q tests/`

## Actualizaciones
El actualizador verifica firmas Ed25519 y la integridad SHA-256.
El repositorio configurado es `ICBSECURITY/XCB-PASSWORD-MANAGER`.
Las actualizaciones remotas requieren publicaciones válidas en GitHub Releases.

## Seguridad
- No compartir contraseñas maestras ni credenciales.
- No publicar `vault.bin`.
- No distribuir claves privadas.
- Mantener protegida la clave privada de publicación.
- Conservar copias de seguridad seguras.

## Distribución
El paquete preparado es un archivo `.tar.gz`, no un paquete Debian `.deb`.

OBSERVACIONES
se esta implementando KDEwallet para que no se tenga que descargarlo aparte admeas de la implementación delo bloqueo automatico y el borrado de 3 0segundos del portapapeles depseus de haver copaido la contrasñea etc este mensaje se borrara despues de haberlo implementado todo lo encesario
