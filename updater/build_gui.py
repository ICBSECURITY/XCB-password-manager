#!/usr/bin/env python3
from pathlib import Path
import py_compile
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "src/xcb_password_manager.py",
    ROOT / "src/xcb_idle_lock.py",
    ROOT / "src/gui/login_window.py",
    ROOT / "src/gui/main_window.py",
    ROOT / "updater/system_dependencies.py",
]

print("=== XCB PASSWORD MANAGER 3.0.1 ===")
print("Comprobando módulos...")

failed = []

for file in FILES:
    if not file.is_file():
        failed.append(f"No existe: {file.relative_to(ROOT)}")
        continue

    try:
        py_compile.compile(str(file), doraise=True)
        print(f"[OK] {file.relative_to(ROOT)}")
    except py_compile.PyCompileError as error:
        failed.append(str(error))

if failed:
    print("\nERRORES:")
    for error in failed:
        print(f"[ERROR] {error}")
    sys.exit(1)

print("\n[OK] Todos los módulos actuales compilan.")
print("[AVISO] La integración funcional de la GUI y el empaquetado")
print("todavía están pendientes. No se ha modificado la bóveda.")
