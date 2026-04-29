"""
Motor de sincronización USB — Botellitas (lado Windows)
Usa ADB para detectar Android y transferir datos.
"""

import os
import sys
import json
import subprocess
import threading
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Callable, List, Dict
from datetime import datetime

from .database import Database

ADB_PATHS = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "adb", "adb.exe"),
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "adb.exe"),
    "adb",
]

ANDROID_DB_PATH    = "/sdcard/Botellitas/botellitas.db"
ANDROID_FOTOS_PATH = "/sdcard/Botellitas/fotos"
ANDROID_SYNC_JSON  = "/sdcard/Botellitas/sync_export.json"


def _find_adb() -> str:
    for path in ADB_PATHS:
        if path == "adb" or os.path.exists(path):
            return path
    raise FileNotFoundError("No se encontró adb.exe.")


def _make_subprocess_kwargs():
    """kwargs para subprocess que evitan la ventana negra en Windows."""
    kwargs = {}
    if sys.platform == 'win32':
        kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
    return kwargs


class SyncManager:
    def __init__(self, db: Database, fotos_path: str):
        self.db = db
        self.fotos_path = Path(fotos_path)
        try:
            self.adb = _find_adb()
        except FileNotFoundError:
            self.adb = None
        self._stop_watch = threading.Event()
        self._watch_thread: Optional[threading.Thread] = None

    def _adb(self, *args, timeout=30) -> subprocess.CompletedProcess:
        if not self.adb:
            raise FileNotFoundError("ADB no disponible")
        cmd = [self.adb] + list(args)
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            **_make_subprocess_kwargs()
        )

    def dispositivo_conectado(self) -> bool:
        try:
            result = self._adb("devices", timeout=5)
            lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
            devices = [l for l in lines[1:] if "\tdevice" in l]
            return len(devices) > 0
        except Exception:
            return False

    def iniciar_vigilancia(self, on_conectado: Callable, on_desconectado: Callable, intervalo: int = 3):
        self._stop_watch.clear()
        estado_anterior = False

        def _watch():
            nonlocal estado_anterior
            while not self._stop_watch.is_set():
                actual = self.dispositivo_conectado()
                if actual and not estado_anterior:
                    on_conectado()
                elif not actual and estado_anterior:
                    on_desconectado()
                estado_anterior = actual
                self._stop_watch.wait(intervalo)

        self._watch_thread = threading.Thread(target=_watch, daemon=True)
        self._watch_thread.start()

    def detener_vigilancia(self):
        self._stop_watch.set()

    def sincronizar(self, progreso_cb: Optional[Callable[[str], None]] = None) -> Dict:
        def log(msg):
            if progreso_cb:
                progreso_cb(msg)

        stats = {
            "enviadas_a_android": 0, "recibidas_de_android": 0,
            "fotos_enviadas": 0, "fotos_recibidas": 0, "errores": [],
        }

        tmpdir = tempfile.mkdtemp(prefix="botellitas_sync_")
        try:
            log("Preparando carpetas en Android...")
            self._adb("shell", "mkdir", "-p", "/sdcard/Botellitas/fotos")

            log("Exportando base de datos local...")
            local_export = os.path.join(tmpdir, "local_export.json")
            datos_locales = self.db.exportar_todo()
            with open(local_export, "w", encoding="utf-8") as f:
                json.dump(datos_locales, f, ensure_ascii=False, indent=2)

            log("Enviando datos al Android...")
            self._adb("push", local_export, ANDROID_SYNC_JSON)

            android_export_local = os.path.join(tmpdir, "android_export.json")
            log("Descargando datos de Android...")
            result = self._adb("pull", "/sdcard/Botellitas/sync_export_android.json", android_export_local)
            if result.returncode == 0 and os.path.exists(android_export_local):
                with open(android_export_local, "r", encoding="utf-8") as f:
                    datos_android = json.load(f)
                log(f"Procesando {len(datos_android)} registros de Android...")
                for botella in datos_android:
                    resultado = self.db.upsert_desde_sync(botella)
                    if resultado in ("inserted", "updated"):
                        stats["recibidas_de_android"] += 1

            log("Sincronizando fotos hacia Android...")
            if self.fotos_path.exists():
                for foto in self.fotos_path.iterdir():
                    if foto.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                        dest = f"{ANDROID_FOTOS_PATH}/{foto.name}"
                        r = self._adb("push", str(foto), dest)
                        if r.returncode == 0:
                            stats["fotos_enviadas"] += 1

            log("Descargando fotos de Android...")
            fotos_tmp = os.path.join(tmpdir, "fotos_android")
            os.makedirs(fotos_tmp, exist_ok=True)
            self._adb("pull", ANDROID_FOTOS_PATH, fotos_tmp)
            for root, dirs, files in os.walk(fotos_tmp):
                for fname in files:
                    if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                        src = os.path.join(root, fname)
                        dst = self.fotos_path / fname
                        if not dst.exists():
                            shutil.copy2(src, dst)
                            stats["fotos_recibidas"] += 1

            uuids_sync = [b["uuid"] for b in datos_locales]
            self.db.marcar_sincronizado(uuids_sync)
            stats["enviadas_a_android"] = len(datos_locales)
            log("✓ Sincronización completada")

        except Exception as e:
            stats["errores"].append(str(e))
            log(f"✗ Error durante sincronización: {e}")
        finally:
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass

        return stats


class BackupManager:
    def __init__(self, db: Database, fotos_path: str, backup_dir: str):
        self.db = db
        self.fotos_path = Path(fotos_path)
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def crear_backup(self, progreso_cb: Optional[Callable[[str], None]] = None) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre = f"botellitas_backup_{ts}"
        dest_zip = self.backup_dir / nombre

        if progreso_cb:
            progreso_cb("Creando copia de seguridad...")

        tmpdir = tempfile.mkdtemp(prefix="botellitas_backup_")
        try:
            db_dest = os.path.join(tmpdir, "botellitas.db")
            self.db.backup(db_dest)
            fotos_dest = os.path.join(tmpdir, "fotos")
            if self.fotos_path.exists():
                shutil.copytree(str(self.fotos_path), fotos_dest)
            zip_path = shutil.make_archive(str(dest_zip), "zip", tmpdir)
            if progreso_cb:
                progreso_cb(f"✓ Backup creado: {os.path.basename(zip_path)}")
            return zip_path
        finally:
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass

    def restaurar_backup(self, zip_path: str, progreso_cb: Optional[Callable[[str], None]] = None):
        import zipfile
        if not os.path.exists(zip_path):
            raise FileNotFoundError(f"No se encontró el backup: {zip_path}")
        if progreso_cb:
            progreso_cb("Validando backup...")
        tmpdir = tempfile.mkdtemp(prefix="botellitas_restore_")
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(tmpdir)
            db_src = os.path.join(tmpdir, "botellitas.db")
            if not os.path.exists(db_src):
                raise ValueError("El backup no contiene una base de datos válida.")
            if progreso_cb:
                progreso_cb("Restaurando base de datos...")
            self.db.restaurar(db_src)
            fotos_src = os.path.join(tmpdir, "fotos")
            if os.path.exists(fotos_src) and self.fotos_path.exists():
                if progreso_cb:
                    progreso_cb("Restaurando fotos...")
                shutil.copytree(fotos_src, str(self.fotos_path), dirs_exist_ok=True)
            if progreso_cb:
                progreso_cb("✓ Restauración completada")
        finally:
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass

    def listar_backups(self) -> List[Dict]:
        backups = []
        for f in sorted(self.backup_dir.glob("botellitas_backup_*.zip"), reverse=True):
            stat = f.stat()
            backups.append({
                "path": str(f),
                "nombre": f.name,
                "fecha": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M"),
                "tamanio_mb": round(stat.st_size / 1024 / 1024, 2),
            })
        return backups
