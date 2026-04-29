"""
Script de empaquetado — genera el .exe de Windows con PyInstaller.
Ejecutar desde la carpeta raíz del proyecto:
    python build_windows.py
"""

import os
import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
ADB_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def check_adb():
    adb_dir = PROJECT_ROOT / "adb"
    adb_exe = adb_dir / "adb.exe"
    if adb_exe.exists():
        print(f"✔ adb.exe encontrado en {adb_dir}")
        return str(adb_dir)
    print(f"⚠ adb.exe no encontrado en {adb_dir}")
    print(f"  Descarga platform-tools desde: {ADB_URL}")
    print(f"  Extrae y copia adb.exe a: {adb_dir}\\")
    print("  (La app se compilará igualmente, pero sin sincronización USB)\n")
    return None


def ensure_assets():
    """Crea la carpeta assets y el icono si no existen."""
    assets_dir = PROJECT_ROOT / "windows_app" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    ico_path = assets_dir / "icon.ico"
    if not ico_path.exists():
        print("Generando icono por defecto…")
        try:
            from PIL import Image
            sizes = [16, 32, 48, 64, 128, 256]
            img = Image.new("RGBA", (256, 256), (14, 33, 110, 255))
            icons = [img.resize((s, s), Image.LANCZOS) for s in sizes]
            icons[0].save(
                str(ico_path), format="ICO",
                sizes=[(s, s) for s in sizes],
                append_images=icons[1:]
            )
            print(f"✔ Icono creado en {ico_path}")
        except Exception as e:
            print(f"  No se pudo crear el icono ({e}). El .exe se compilará sin icono.")
            return assets_dir, None

    return assets_dir, ico_path if ico_path.exists() else None


def build_exe():
    print("\n═══ Botellitas — Build Windows .exe ═══\n")

    adb_dir = check_adb()
    assets_dir, ico_path = ensure_assets()

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", "Botellitas",
        "--hidden-import", "PIL._tkinter_finder",
        "--hidden-import", "customtkinter",
        "--hidden-import", "tkinter",
        "--hidden-import", "sqlite3",
        "--collect-all", "customtkinter",
    ]

    if ico_path:
        cmd += ["--icon", str(ico_path)]

    core_dir = PROJECT_ROOT / "core"
    if core_dir.exists():
        cmd += ["--add-data", f"{core_dir}{os.pathsep}core"]

    if assets_dir.exists() and any(assets_dir.iterdir()):
        cmd += ["--add-data", f"{assets_dir}{os.pathsep}windows_app/assets"]

    if adb_dir:
        adb_path = Path(adb_dir)
        for dll in ["adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll"]:
            f = adb_path / dll
            if f.exists():
                cmd += ["--add-binary", f"{f}{os.pathsep}adb"]

    cmd.append(str(PROJECT_ROOT / "windows_app" / "main.py"))

    print("Ejecutando PyInstaller…")
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))

    if result.returncode == 0:
        exe_path = PROJECT_ROOT / "dist" / "Botellitas.exe"
        if exe_path.exists():
            print(f"\n✅ Ejecutable generado: {exe_path}")
            print(f"   Tamaño: {exe_path.stat().st_size / 1024 / 1024:.1f} MB")
        else:
            print("\n✅ Build completado — busca Botellitas.exe en la carpeta dist/")
    else:
        print("\n✗ Error durante el build. Revisa la salida anterior.")
        sys.exit(1)


if __name__ == "__main__":
    missing = []
    try:
        import PyInstaller
    except ImportError:
        missing.append("pyinstaller")
    try:
        import customtkinter
    except ImportError:
        missing.append("customtkinter")
    try:
        from PIL import Image
    except ImportError:
        missing.append("pillow")

    if missing:
        print(f"Instalando dependencias faltantes: {', '.join(missing)}")
        subprocess.run([sys.executable, "-m", "pip", "install"] + missing)

    build_exe()
