"""
Ventana principal con sidebar, navegación, modo claro/oscuro y estadísticas.
"""
import os
import customtkinter as ctk
from tkinter import messagebox
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from core.theme import get_tema, toggle_tema
from core.logger import get_logger

from .galeria_view    import GaleriaView
from .formulario_view import FormularioView
from .importar_view   import ImportarView
from .sync_view       import SyncView
from .backup_view     import BackupView
from .editar_bd_view  import EditarBDView
from .estadisticas_view import EstadisticasView

MENU_ITEMS = [
    ("🍾  Galería",             "galeria"),
    ("➕  Nueva botella",        "nueva"),
    ("📥  Importar Calibre",     "importar"),
    ("📊  Estadísticas",         "estadisticas"),
    ("🔄  Sincronizar USB",      "sync"),
    ("💾  Copias de seguridad",  "backup"),
    ("✏️  Editar base de datos", "editar_bd"),
]

class MainWindow(ctk.CTk):
    def __init__(self, db, sync_mgr, backup_mgr, fotos_path):
        super().__init__()
        self.db = db
        self.sync_mgr   = sync_mgr
        self.backup_mgr = backup_mgr
        self.fotos_path = fotos_path
        self.log = get_logger()

        self.title("🍾 Botellitas — Gestión de Colección")
        self.geometry("1300x800")
        self.minsize(1024, 680)

        self._botones_menu = {}
        self._build_ui()
        self._navegar("galeria")

        self.sync_mgr.iniciar_vigilancia(
            on_conectado=self._android_conectado,
            on_desconectado=self._android_desconectado,
        )

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        t = get_tema()
        self._sidebar = ctk.CTkFrame(self, width=230, corner_radius=0,
                                      fg_color=t["bg_sidebar"])
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_propagate(False)
        self._sidebar.grid_rowconfigure(10, weight=1)

        # Logo
        self._logo = ctk.CTkLabel(self._sidebar, text="🍾\nBotellitas",
                                   font=ctk.CTkFont(size=22, weight="bold"),
                                   text_color=t["texto"])
        self._logo.pack(pady=(28, 16))

        ctk.CTkLabel(self._sidebar, text="─" * 26,
                     text_color=t["separador"]).pack()

        for label, key in MENU_ITEMS:
            btn = ctk.CTkButton(
                self._sidebar, text=label, anchor="w",
                fg_color="transparent",
                hover_color=t["acento2"],
                text_color=t["texto"],
                font=ctk.CTkFont(size=13),
                corner_radius=6, height=42,
                command=lambda k=key: self._navegar(k),
            )
            btn.pack(fill="x", padx=10, pady=2)
            self._botones_menu[key] = btn

        # Espaciador
        ctk.CTkLabel(self._sidebar, text="").pack(expand=True)

        # Toggle tema
        self._btn_tema = ctk.CTkButton(
            self._sidebar,
            text="☀️  Modo claro" if get_tema()["nombre"] == "oscuro" else "🌙  Modo oscuro",
            fg_color=t["acento2"], hover_color=t["acento2_hover"],
            font=ctk.CTkFont(size=12), height=34, corner_radius=6,
            command=self._toggle_tema,
        )
        self._btn_tema.pack(fill="x", padx=10, pady=6)

        # Estado USB
        self._label_usb = ctk.CTkLabel(
            self._sidebar, text="📵 Android desconectado",
            text_color=t["texto_dim"], font=ctk.CTkFont(size=11), wraplength=200,
        )
        self._label_usb.pack(pady=(0, 16), padx=8)

        # Área de contenido
        self._content = ctk.CTkFrame(self, corner_radius=0,
                                      fg_color=get_tema()["bg_principal"])
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)

    def _navegar(self, key: str):
        for w in self._content.winfo_children():
            w.destroy()
        t = get_tema()
        for k, btn in self._botones_menu.items():
            btn.configure(fg_color=t["acento"] if k == key else "transparent")
        vista = self._crear_vista(key)
        if vista:
            vista.grid(row=0, column=0, sticky="nsew")

    def _crear_vista(self, key: str):
        kw = dict(master=self._content, db=self.db, fotos_path=self.fotos_path)
        if key == "galeria":
            return GaleriaView(**kw,
                on_editar=lambda bid: self._abrir_edicion(bid))
        elif key == "nueva":
            return FormularioView(**kw,
                on_guardado=lambda: self._navegar("galeria"))
        elif key == "importar":
            return ImportarView(**kw)
        elif key == "estadisticas":
            return EstadisticasView(**kw)
        elif key == "sync":
            return SyncView(master=self._content, sync_mgr=self.sync_mgr)
        elif key == "backup":
            return BackupView(master=self._content, backup_mgr=self.backup_mgr)
        elif key == "editar_bd":
            return EditarBDView(**kw)

    def _abrir_edicion(self, botella_id: int):
        for w in self._content.winfo_children():
            w.destroy()
        for btn in self._botones_menu.values():
            btn.configure(fg_color="transparent")
        botella = self.db.obtener_botella(botella_id)
        FormularioView(
            master=self._content, db=self.db, fotos_path=self.fotos_path,
            botella_existente=botella,
            on_guardado=lambda: self._navegar("galeria"),
        ).grid(row=0, column=0, sticky="nsew")

    # ── Tema ─────────────────────────────────────────────────────────────────

    def _toggle_tema(self):
        t = toggle_tema()
        ctk.set_appearance_mode(t["ctk_mode"])
        # Actualizar colores del sidebar
        self._sidebar.configure(fg_color=t["bg_sidebar"])
        self._logo.configure(text_color=t["texto"])
        self._label_usb.configure(text_color=t["texto_dim"])
        self._content.configure(fg_color=t["bg_principal"])
        self._btn_tema.configure(
            text="☀️  Modo claro" if t["nombre"] == "oscuro" else "🌙  Modo oscuro",
            fg_color=t["acento2"], hover_color=t["acento2_hover"],
        )
        for k, btn in self._botones_menu.items():
            btn.configure(text_color=t["texto"], hover_color=t["acento2"])
        # Refrescar vista actual
        for w in self._content.winfo_children():
            w.destroy()
        self._navegar(next(
            (k for k, btn in self._botones_menu.items()
             if btn.cget("fg_color") == get_tema()["acento"]), "galeria"
        ))

    # ── USB ──────────────────────────────────────────────────────────────────

    def _android_conectado(self):
        t = get_tema()
        self.after(0, lambda: self._label_usb.configure(
            text="📱 Android conectado", text_color=t["exito"]))
        self.after(0, lambda: messagebox.showinfo(
            "Android detectado",
            "Dispositivo Android conectado por USB.\n"
            "Ve a 'Sincronizar USB' para sincronizar."
        ))

    def _android_desconectado(self):
        self.after(0, lambda: self._label_usb.configure(
            text="📵 Android desconectado",
            text_color=get_tema()["texto_dim"]))
