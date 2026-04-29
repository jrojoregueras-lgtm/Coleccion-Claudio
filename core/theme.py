"""
Sistema de temas claro/oscuro compartido.
Guarda preferencia en ~/Botellitas/config.json
"""
import os
import json

CONFIG_PATH = os.path.join(os.path.expanduser("~"), "Botellitas", "config.json")

TEMAS = {
    "oscuro": {
        "nombre": "oscuro",
        "bg_principal":   "#0d0d1a",
        "bg_sidebar":     "#1a1a2e",
        "bg_card":        "#16213e",
        "bg_panel":       "#0f1b2d",
        "bg_input":       "#1e2a3a",
        "acento":         "#e94560",
        "acento_hover":   "#c73652",
        "acento2":        "#0f3460",
        "acento2_hover":  "#1a4a80",
        "texto":          "#ffffff",
        "texto_sec":      "#aaaaaa",
        "texto_dim":      "#555555",
        "borde":          "#0f3460",
        "exito":          "#4ade80",
        "aviso":          "#fbbf24",
        "error":          "#f87171",
        "separador":      "#444444",
        # CustomTkinter appearance
        "ctk_mode":       "dark",
        "ctk_color":      "blue",
    },
    "claro": {
        "nombre": "claro",
        "bg_principal":   "#f0f4f8",
        "bg_sidebar":     "#ffffff",
        "bg_card":        "#ffffff",
        "bg_panel":       "#e8edf2",
        "bg_input":       "#ffffff",
        "acento":         "#e94560",
        "acento_hover":   "#c73652",
        "acento2":        "#1a73e8",
        "acento2_hover":  "#1558b0",
        "texto":          "#1a1a2e",
        "texto_sec":      "#555566",
        "texto_dim":      "#999999",
        "borde":          "#d0d8e8",
        "exito":          "#16a34a",
        "aviso":          "#d97706",
        "error":          "#dc2626",
        "separador":      "#d0d8e8",
        # CustomTkinter appearance
        "ctk_mode":       "light",
        "ctk_color":      "blue",
    }
}

_tema_actual = None

def cargar_config() -> dict:
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def guardar_config(config: dict):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    try:
        actual = cargar_config()
        actual.update(config)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(actual, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def get_tema() -> dict:
    global _tema_actual
    if _tema_actual is None:
        config = cargar_config()
        nombre = config.get("tema", "oscuro")
        _tema_actual = TEMAS.get(nombre, TEMAS["oscuro"])
    return _tema_actual

def set_tema(nombre: str):
    global _tema_actual
    _tema_actual = TEMAS.get(nombre, TEMAS["oscuro"])
    guardar_config({"tema": nombre})

def toggle_tema() -> dict:
    actual = get_tema()
    nuevo = "claro" if actual["nombre"] == "oscuro" else "oscuro"
    set_tema(nuevo)
    return get_tema()

def es_oscuro() -> bool:
    return get_tema()["nombre"] == "oscuro"
