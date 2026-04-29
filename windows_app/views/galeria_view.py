"""
Vista Galería — lazy scroll, caché de miniaturas, búsqueda con autocompletado,
vista lista/cuadrícula, ordenación, tema claro/oscuro.
"""
import os, sys, threading
from tkinter import StringVar
from typing import Optional, Callable, List
import customtkinter as ctk
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from core.theme import get_tema
from core.thumbnail_cache import cargar_miniatura

THUMB_SIZE   = (160, 200)
COLS_DEFAULT = 5
BATCH_SIZE   = 50   # tarjetas renderizadas por lote


def _thumb_async(path, size=THUMB_SIZE):
    """Carga miniatura desde caché en hilo secundario."""
    return cargar_miniatura(path, size)


class AutocompleteEntry(ctk.CTkEntry):
    """Entry con desplegable de sugerencias."""

    def __init__(self, master, opciones: List[str], on_change=None, **kw):
        super().__init__(master, **kw)
        self._opciones = opciones
        self._on_change = on_change
        self._popup: Optional[ctk.CTkToplevel] = None
        self._var = StringVar()
        self.configure(textvariable=self._var)
        self._var.trace_add("write", self._on_write)
        self.bind("<FocusOut>", self._cerrar_popup)
        self.bind("<Escape>",   self._cerrar_popup)
        self.bind("<Down>",     self._foco_popup)

    def _on_write(self, *_):
        texto = self._var.get().strip().lower()
        if self._on_change:
            self._on_change(texto)
        if len(texto) < 1:
            self._cerrar_popup()
            return
        sugs = [o for o in self._opciones if texto in o.lower()][:10]
        if sugs:
            self._mostrar_popup(sugs)
        else:
            self._cerrar_popup()

    def _mostrar_popup(self, sugs):
        self._cerrar_popup()
        t = get_tema()
        pop = ctk.CTkToplevel(self)
        pop.wm_overrideredirect(True)
        pop.attributes("-topmost", True)
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        pop.geometry(f"240x{min(len(sugs)*30, 220)}+{x}+{y}")
        pop.configure(fg_color=t["bg_card"])
        for sug in sugs:
            btn = ctk.CTkButton(
                pop, text=sug, anchor="w", height=28,
                fg_color="transparent", hover_color=t["acento2"],
                text_color=t["texto"], font=ctk.CTkFont(size=11),
                command=lambda s=sug: self._elegir(s),
            )
            btn.pack(fill="x", padx=2, pady=1)
        self._popup = pop

    def _elegir(self, sug):
        self._var.set(sug)
        self._cerrar_popup()

    def _cerrar_popup(self, *_):
        if self._popup:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None

    def _foco_popup(self, *_):
        if self._popup:
            for w in self._popup.winfo_children():
                w.focus_set()
                break

    def get_text(self):
        return self._var.get()

    def set_text(self, v):
        self._var.set(v)


class TarjetaBotella(ctk.CTkFrame):
    def __init__(self, master, botella, on_click, **kw):
        t = get_tema()
        super().__init__(master, corner_radius=10,
                         fg_color=t["bg_card"],
                         border_color=t["borde"], border_width=1, **kw)
        self.botella  = botella
        self.on_click = on_click
        self._ctkimg  = None
        self._build(t)
        self.bind("<Button-1>", self._clicked)
        for c in self.winfo_children():
            c.bind("<Button-1>", self._clicked)

    def _build(self, t):
        self._img_lbl = ctk.CTkLabel(
            self, text="", width=THUMB_SIZE[0], height=THUMB_SIZE[1],
            fg_color=t["bg_panel"], corner_radius=8)
        self._img_lbl.pack(pady=(8, 4), padx=8)

        ctk.CTkLabel(
            self, text=self.botella.get("marca", ""),
            font=ctk.CTkFont(size=11, weight="bold"),
            wraplength=150, text_color=t["texto"],
        ).pack(padx=6, pady=(0, 2))

        info = " · ".join(filter(None, [
            self.botella.get("pais"), self.botella.get("tipo_licor")]))
        ctk.CTkLabel(
            self, text=info, font=ctk.CTkFont(size=10),
            text_color=t["texto_sec"], wraplength=150,
        ).pack(padx=6, pady=(0, 8))

    def set_imagen(self, img):
        if img:
            self._ctkimg = img
            self._img_lbl.configure(image=img, text="")
        else:
            self._img_lbl.configure(text="📷", font=ctk.CTkFont(size=36))

    def _clicked(self, _=None):
        self.on_click(self.botella["id"])


class GaleriaView(ctk.CTkFrame):
    def __init__(self, master, db, fotos_path, on_editar, **kw):
        t = get_tema()
        super().__init__(master, corner_radius=0, fg_color=t["bg_principal"], **kw)
        self.db        = db
        self.fotos_path = fotos_path
        self.on_editar  = on_editar
        self._filtros   = {}
        self._orden     = "marca"
        self._vista     = "grid"
        self._botellas  = []
        self._tarjetas  = []
        self._render_offset = 0
        self._stop_imgs = threading.Event()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_toolbar(t)
        self._build_filtros(t)
        self._build_area()
        self._cargar_datos()

    # ── Barra herramientas ───────────────────────────────────────────────────

    def _build_toolbar(self, t):
        bar = ctk.CTkFrame(self, fg_color=t["bg_panel"], height=52, corner_radius=0)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)

        # Autocompletado
        marcas = self.db.valores_unicos("marca")
        self._search = AutocompleteEntry(
            bar, opciones=marcas,
            on_change=self._busqueda_global,
            width=240, height=32,
            placeholder_text="🔍 Buscar en todos los campos…",
            font=ctk.CTkFont(size=11),
        )
        self._search.pack(side="left", padx=12, pady=10)

        # Ordenación
        ctk.CTkLabel(bar, text="Ordenar:", font=ctk.CTkFont(size=11),
                     text_color=t["texto_sec"]).pack(side="left")
        self._var_orden = StringVar(value="Marca")
        ctk.CTkComboBox(
            bar, variable=self._var_orden,
            values=["Marca","País","Tipo licor","Graduación","Precio","Fecha compra"],
            width=130, height=28, font=ctk.CTkFont(size=11),
            command=self._cambiar_orden,
        ).pack(side="left", padx=8)

        # Vista lista/cuadrícula
        self._btn_vista = ctk.CTkButton(
            bar, text="☰ Lista", width=90, height=28,
            fg_color=t["acento2"], hover_color=t["acento2_hover"],
            font=ctk.CTkFont(size=11), command=self._toggle_vista,
        )
        self._btn_vista.pack(side="left", padx=4)

        # Exportar Excel
        ctk.CTkButton(
            bar, text="📊 Exportar Excel", width=130, height=28,
            fg_color="#1a3a2a", hover_color="#255c40",
            font=ctk.CTkFont(size=11), command=self._exportar_excel,
        ).pack(side="left", padx=4)

        self._lbl_total = ctk.CTkLabel(bar, text="",
                                        font=ctk.CTkFont(size=11),
                                        text_color=t["texto_sec"])
        self._lbl_total.pack(side="right", padx=16)

    # ── Filtros ──────────────────────────────────────────────────────────────

    def _build_filtros(self, t):
        panel = ctk.CTkFrame(self, fg_color=t["bg_panel"], height=64, corner_radius=0)
        panel.grid(row=1, column=0, sticky="ew")
        panel.grid_propagate(False)

        FILTROS = [
            ("Marca",      "marca"),
            ("Destilería", "destileria"),
            ("País",       "pais"),
            ("Tipo licor", "tipo_licor"),
            ("Envase",     "tipo_envase"),
            ("Graduación", "graduacion"),
        ]
        self._vars_filtro = {}
        for i, (label, key) in enumerate(FILTROS):
            f = ctk.CTkFrame(panel, fg_color="transparent")
            f.grid(row=0, column=i, padx=5, pady=8, sticky="ew")
            ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=10),
                         text_color=t["texto_sec"]).pack(anchor="w")
            var = StringVar()
            var.trace_add("write",
                lambda *a, k=key, v=var: self._aplicar_filtro(k, v.get()))
            opts = [""] + self.db.valores_unicos(key)
            combo = ctk.CTkComboBox(f, variable=var, values=opts,
                                    width=122, height=26,
                                    font=ctk.CTkFont(size=11))
            combo.pack()
            self._vars_filtro[key] = (var, combo)

        ctk.CTkButton(
            panel, text="✖ Limpiar", width=76, height=26,
            fg_color=t["acento"], hover_color=t["acento_hover"],
            font=ctk.CTkFont(size=11), command=self._limpiar_filtros,
        ).grid(row=0, column=len(FILTROS), padx=8, pady=20)
        panel.grid_columnconfigure(list(range(len(FILTROS))), weight=1)

    # ── Área scroll ──────────────────────────────────────────────────────────

    def _build_area(self):
        t = get_tema()
        self._area = ctk.CTkScrollableFrame(
            self, fg_color=t["bg_principal"], corner_radius=0)
        self._area.grid(row=2, column=0, sticky="nsew")
        # Detectar scroll para lazy loading
        self._area._scrollbar.configure(command=self._on_scroll)

    def _on_scroll(self, *args):
        self._area._parent_canvas.yview(*args)
        # Cargar más si llegamos al final
        if args[0] == "moveto" and float(args[1]) > 0.85:
            self._cargar_mas()

    # ── Datos y renderizado ──────────────────────────────────────────────────

    ORDEN_MAP = {
        "Marca": "marca", "País": "pais", "Tipo licor": "tipo_licor",
        "Graduación": "graduacion", "Precio": "precio",
        "Fecha compra": "fecha_compra",
    }

    def _cargar_datos(self):
        self._stop_imgs.set()
        self._stop_imgs = threading.Event()

        col  = self.ORDEN_MAP.get(self._var_orden.get() if hasattr(self, "_var_orden") else "Marca", "marca")
        busq = self._search.get_text().strip() if hasattr(self, "_search") else ""

        if busq:
            todos = self.db.listar_botellas(orden=col)
            bl = busq.lower()
            self._botellas = [b for b in todos if any(
                bl in str(v).lower()
                for k, v in b.items()
                if k not in ("id","foto_path","uuid","device_id",
                             "created_at","updated_at","deleted") and v
            )]
        else:
            self._botellas = self.db.listar_botellas(
                filtros=self._filtros or None, orden=col)

        self._lbl_total.configure(text=f"{len(self._botellas)} botella(s)")
        self._render_offset = 0
        self._tarjetas.clear()

        for w in self._area.winfo_children():
            w.destroy()

        if not self._botellas:
            ctk.CTkLabel(self._area, text="No hay botellas",
                         font=ctk.CTkFont(size=16),
                         text_color=get_tema()["texto_dim"]).pack(pady=60)
            return

        if self._vista == "grid":
            self._area.grid_columnconfigure(list(range(COLS_DEFAULT)), weight=1)
            self._cargar_lote()
        else:
            self._renderizar_lista()

    def _cargar_lote(self):
        """Renderiza el siguiente lote de BATCH_SIZE tarjetas."""
        t   = get_tema()
        fin = min(self._render_offset + BATCH_SIZE, len(self._botellas))
        lote = self._botellas[self._render_offset:fin]

        nuevas = []
        for i, b in enumerate(lote):
            idx  = self._render_offset + i
            fila, col = divmod(idx, COLS_DEFAULT)
            tarj = TarjetaBotella(self._area, botella=b, on_click=self.on_editar)
            tarj.grid(row=fila, column=col, padx=8, pady=8, sticky="nsew")
            self._tarjetas.append(tarj)
            nuevas.append((tarj, b))

        self._render_offset = fin

        # Cargar imágenes del lote en hilo
        stop = self._stop_imgs
        threading.Thread(
            target=self._imgs_lote, args=(nuevas, stop), daemon=True
        ).start()

    def _cargar_mas(self):
        if self._vista == "grid" and self._render_offset < len(self._botellas):
            self._cargar_lote()

    def _imgs_lote(self, lote, stop_event):
        for tarj, b in lote:
            if stop_event.is_set():
                break
            img = _thumb_async(b.get("foto_path"))
            if not stop_event.is_set():
                self.after(0, lambda t=tarj, i=img: t.set_imagen(i))

    def _renderizar_lista(self):
        t = get_tema()
        for w in self._area.winfo_children():
            w.destroy()

        if not self._botellas:
            ctk.CTkLabel(self._area, text="No hay botellas",
                         text_color=t["texto_dim"]).pack(pady=40)
            return

        hdr = ctk.CTkFrame(self._area, fg_color=t["bg_panel"],
                           height=30, corner_radius=4)
        hdr.pack(fill="x", pady=(0, 2))
        for txt, w in [("Marca", 220), ("País", 100), ("Tipo", 120),
                        ("Destilería", 160), ("Grad.%", 60),
                        ("Precio", 70), ("Envase", 110)]:
            ctk.CTkLabel(hdr, text=txt, width=w,
                         font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=t["texto_sec"]).pack(side="left", padx=4)

        for b in self._botellas:
            fila = ctk.CTkFrame(self._area, fg_color=t["bg_card"],
                                corner_radius=4, height=34)
            fila.pack(fill="x", pady=1)
            fila.pack_propagate(False)
            for val, w in [
                (b.get("marca",""), 220), (b.get("pais") or "—", 100),
                (b.get("tipo_licor") or "—", 120),
                (b.get("destileria") or "—", 160),
                (str(b.get("graduacion") or "—"), 60),
                (str(b.get("precio") or "—"), 70),
                (b.get("tipo_envase") or "—", 110),
            ]:
                ctk.CTkLabel(fila, text=val, width=w,
                             font=ctk.CTkFont(size=11),
                             text_color=t["texto"], anchor="w").pack(
                                 side="left", padx=4)
            bid = b["id"]
            ctk.CTkButton(fila, text="✏", width=30, height=26,
                          fg_color=t["acento2"], hover_color=t["acento2_hover"],
                          font=ctk.CTkFont(size=11),
                          command=lambda i=bid: self.on_editar(i)).pack(
                              side="right", padx=4)

    # ── Acciones ─────────────────────────────────────────────────────────────

    def _aplicar_filtro(self, campo, valor):
        if valor: self._filtros[campo] = valor
        else: self._filtros.pop(campo, None)
        self._search.set_text("")
        self._cargar_datos()

    def _limpiar_filtros(self):
        self._filtros.clear()
        self._search.set_text("")
        for var, _ in self._vars_filtro.values():
            var.set("")
        self._cargar_datos()

    def _busqueda_global(self, _texto=None):
        self._filtros.clear()
        for var, _ in self._vars_filtro.values():
            var.set("")
        self._cargar_datos()

    def _cambiar_orden(self, _=None):
        self._cargar_datos()

    def _toggle_vista(self):
        if self._vista == "grid":
            self._vista = "lista"
            self._btn_vista.configure(text="⊞ Cuadrícula")
            self._renderizar_lista()
        else:
            self._vista = "grid"
            self._btn_vista.configure(text="☰ Lista")
            self._render_offset = 0
            for w in self._area.winfo_children():
                w.destroy()
            self._area.grid_columnconfigure(list(range(COLS_DEFAULT)), weight=1)
            self._cargar_lote()

    def _exportar_excel(self):
        from tkinter import filedialog, messagebox
        path = filedialog.asksaveasfilename(
            title="Guardar Excel",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile="botellitas_coleccion.xlsx",
        )
        if not path:
            return
        try:
            from core.exportar import exportar_excel
            exportar_excel(self._botellas, path)
            messagebox.showinfo("Excel exportado",
                                f"Colección guardada en:\n{path}")
        except ImportError:
            messagebox.showerror("Falta dependencia",
                                 "Instala openpyxl:\npip install openpyxl")
        except Exception as e:
            messagebox.showerror("Error", str(e))
