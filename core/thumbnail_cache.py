"""
Caché de miniaturas en disco — evita redimensionar fotos en cada arranque.
"""
import os
import hashlib
from pathlib import Path
from typing import Optional

CACHE_DIR = os.path.join(os.path.expanduser("~"), "Botellitas", "thumbs")
THUMB_SIZE = (160, 200)

def _hash_path(path: str) -> str:
    return hashlib.md5(path.encode()).hexdigest()

def get_thumb_path(foto_path: str) -> str:
    nombre = _hash_path(foto_path) + ".jpg"
    return os.path.join(CACHE_DIR, nombre)

def cargar_miniatura(foto_path: str, size=THUMB_SIZE):
    """
    Devuelve una CTkImage desde caché o la genera y guarda.
    Importa customtkinter solo cuando se llama (no en Android).
    """
    if not foto_path or not os.path.exists(foto_path):
        return None
    try:
        from PIL import Image
        import customtkinter as ctk

        os.makedirs(CACHE_DIR, exist_ok=True)
        thumb_path = get_thumb_path(foto_path)

        # Verificar si la caché es válida (más nueva que el original)
        if os.path.exists(thumb_path):
            if os.path.getmtime(thumb_path) >= os.path.getmtime(foto_path):
                img = Image.open(thumb_path)
                return ctk.CTkImage(light_image=img, dark_image=img, size=size)

        # Generar y guardar miniatura
        img = Image.open(foto_path)
        img.thumbnail(size, Image.LANCZOS)
        img = img.convert("RGB")
        img.save(thumb_path, "JPEG", quality=85, optimize=True)
        return ctk.CTkImage(light_image=img, dark_image=img, size=size)
    except Exception:
        return None

def limpiar_cache_huerfana(fotos_existentes: list):
    """Elimina thumbs cuya foto original ya no existe."""
    if not os.path.exists(CACHE_DIR):
        return
    hashes_validos = {_hash_path(p) + ".jpg" for p in fotos_existentes if p}
    for f in Path(CACHE_DIR).glob("*.jpg"):
        if f.name not in hashes_validos:
            try:
                f.unlink()
            except Exception:
                pass
