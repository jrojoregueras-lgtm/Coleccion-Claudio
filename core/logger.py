"""
Logger centralizado — guarda errores en ~/Botellitas/errores.log
"""
import os
import sys
import logging
import traceback
from datetime import datetime

DATA_DIR = os.path.join(os.path.expanduser("~"), "Botellitas")
LOG_PATH = os.path.join(DATA_DIR, "errores.log")

def setup_logger():
    os.makedirs(DATA_DIR, exist_ok=True)
    logger = logging.getLogger("botellitas")
    logger.setLevel(logging.DEBUG)
    if not logger.handlers:
        fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        logger.addHandler(ch)
    return logger

def get_logger():
    return logging.getLogger("botellitas")

def log_exception(e: Exception, contexto: str = ""):
    logger = get_logger()
    msg = f"{contexto}: {e}\n{traceback.format_exc()}" if contexto else str(e)
    logger.error(msg)

def verificar_integridad_bd(db_path: str) -> tuple[bool, str]:
    """Verifica integridad de la BD SQLite. Devuelve (ok, mensaje)."""
    import sqlite3
    try:
        conn = sqlite3.connect(db_path)
        resultado = conn.execute("PRAGMA integrity_check").fetchone()
        conn.close()
        if resultado and resultado[0] == "ok":
            return True, "Base de datos OK"
        return False, f"Problema de integridad: {resultado[0] if resultado else 'desconocido'}"
    except Exception as e:
        return False, f"Error al verificar BD: {e}"
