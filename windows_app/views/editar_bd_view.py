"""
Vista Editar Base de Datos — tabla editable completa.
Permite editar cualquier campo directamente y actualizar foto.
"""

import os
from tkinter import ttk, messagebox, filedialog, StringVar
import tkinter as tk
import customtkinter as ctk
import shutil
from pathlib import Path


COLUMNAS = [
    ("id",           "ID",           50,  False),
    ("marca",        "Marca",        150, True),
    ("destileria",   "Destilería",   130, True),
    ("pais",         "País",          90, True),
    ("tipo_licor",   "Tipo licor",   110, True),
    ("tipo_envase",  "Tipo envase",  100, True),
    ("graduacion",   "Grad. %",       70, True),
    ("precio",       "Precio €",      70, True),
    ("fecha_compra", "F. Compra",    100, True),
    ("descripcion",  "Descripción",  200, True),
    ("notas",        "Notas",        150, True),
    ("foto_path",    "Foto",         200, True),
]


class EditarBDView(ctk.CTkFrame):
    def __init__(self, master, db, fotos_path: str, **kwargs):
        super().__init__(master, corner_radius=0, fg_color="transparent", **kwargs)
        self.db = db
        self.fotos_path = fotos_path
        self._botellas = []
        self._filtro_var = StringVar()
        self._filtro_var.trace_add("write", lambda *a: self._filtrar())

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build()
        self._cargar_tabla()

    def _build(self):
        # Cabecera
        top = ctk.CTkFrame(self, fg_color="#0f1b2d", height=56, corner_radius=0)
        top.grid(row=0, column=0, sticky="ew")
        top.pack_propagate(False)

        ctk.CTkLabel(top, text="✏️ Editar base de datos",
                     font=ctk.CTkFont(size=18, weight="bold"), text_color="white").pack(side="left", padx=20, pady=12)

        ctk.CTkEntry(top, textvariable=self._filtro_var, width=240, height=30,
                     placeholder_text="🔍 Buscar por marca…").pack(side="left", padx=12)

        ctk.CTkButton(top, text="➕ Nueva botella", width=130, height=30,
                      command=self._nueva).pack(side="right", padx=8)
        ctk.CTkButton(top, text="🗑️ Eliminar seleccionada", width=170, height=30,
                      fg_color="#6b2121", hover_color="#8b2e2e",
                      command=self._eliminar_sel).pack(side="right", padx=4)

        # Tabla con scrollbars
        tabla_frame = ctk.CTkFrame(self, fg_color="#0d0d1a", corner_radius=0)
        tabla_frame.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        tabla_frame.grid_rowconfigure(0, weight=1)
        tabla_frame.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview",
            background="#16213e", foreground="white",
            fieldbackground="#16213e", rowheight=28,
            font=("Segoe UI", 10),
        )
        style.configure("Treeview.Heading",
            background="#0f3460", foreground="white",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Treeview", background=[("selected", "#e94560")])

        cols = [c[0] for c in COLUMNAS]
        self._tree = ttk.Treeview(tabla_frame, columns=cols, show="headings",
                                   selectmode="browse")
        for col_id, nombre, ancho, _ in COLUMNAS:
            self._tree.heading(col_id, text=nombre,
                               command=lambda c=col_id: self._ordenar(c))
            self._tree.column(col_id, width=ancho, minwidth=40)

        vsb = ttk.Scrollbar(tabla_frame, orient="vertical", command=self._tree.yview)
        hsb = ttk.Scrollbar(tabla_frame, orient="horizontal", command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self._tree.bind("<Double-1>", self._doble_click)

        # Panel inferior — editor inline
        self._panel_edicion = ctk.CTkFrame(self, fg_color="#16213e", height=0, corner_radius=0)
        self._panel_edicion.grid(row=2, column=0, sticky="ew")

    # ── Carga y filtrado ────────────────────────────────────────

    def _cargar_tabla(self, orden="marca"):
        self._botellas = self.db.listar_botellas(orden=orden)
        self._refrescar_tree(self._botellas)

    def _refrescar_tree(self, botellas):
        self._tree.delete(*self._tree.get_children())
        for b in botellas:
            vals = [b.get(c[0], "") or "" for c in COLUMNAS]
            self._tree.insert("", "end", iid=str(b["id"]), values=vals)

    def _filtrar(self):
        texto = self._filtro_var.get().strip().lower()
        if not texto:
            self._refrescar_tree(self._botellas)
        else:
            filtrados = [b for b in self._botellas if texto in (b.get("marca") or "").lower()]
            self._refrescar_tree(filtrados)

    def _ordenar(self, col):
        self._cargar_tabla(orden=col)

    # ── Acciones ────────────────────────────────────────────────

    def _doble_click(self, event):
        item = self._tree.selection()
        if not item:
            return
        bid = int(item[0])
        botella = self.db.obtener_botella(bid)
        if botella:
            self._abrir_editor(botella)

    def _nueva(self):
        self._abrir_editor(None)

    def _eliminar_sel(self):
        item = self._tree.selection()
        if not item:
            messagebox.showinfo("Sin selección", "Selecciona una botella primero.")
            return
        bid = int(item[0])
        botella = self.db.obtener_botella(bid)
        marca = botella.get("marca", "") if botella else ""
        if messagebox.askyesno("Confirmar", f"¿Eliminar '{marca}'?"):
            self.db.eliminar_botella(bid)
            self._cargar_tabla()

    def _abrir_editor(self, botella):
        ventana = _VentanaEdicion(self, botella, self.db, self.fotos_path,
                                   on_guardado=self._cargar_tabla)
        self.wait_window(ventana)


class _VentanaEdicion(ctk.CTkToplevel):
    def __init__(self, parent, botella, db, fotos_path, on_guardado):
        super().__init__(parent)
        self.botella = botella
        self.db = db
        self.fotos_path = fotos_path
        self.on_guardado = on_guardado
        self._nueva_foto = None

        titulo = f"✏️ Editar — {botella['marca']}" if botella else "➕ Nueva botella"
        self.title(titulo)
        self.geometry("560x700")
        self.grab_set()

        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=16, pady=12)
        scroll.grid_columnconfigure(1, weight=1)

        self._vars = {}
        campos_edit = [c for c in COLUMNAS if c[3]]
        for i, (campo, etiqueta, ancho, _) in enumerate(campos_edit):
            ctk.CTkLabel(scroll, text=etiqueta, font=ctk.CTkFont(size=11),
                         text_color="#ccc").grid(row=i, column=0, padx=8, pady=5, sticky="w")

            if campo == "foto_path":
                frame = ctk.CTkFrame(scroll, fg_color="transparent")
                frame.grid(row=i, column=1, padx=8, pady=5, sticky="ew")
                var = StringVar(value=botella.get(campo, "") if botella else "")
                self._vars[campo] = var
                entry = ctk.CTkEntry(frame, textvariable=var, font=ctk.CTkFont(size=10))
                entry.pack(side="left", fill="x", expand=True)
                ctk.CTkButton(frame, text="📁", width=36, height=28,
                              command=self._sel_foto).pack(side="left", padx=4)
            elif campo in ("descripcion", "notas"):
                var = None
                self._vars[campo] = None
                txt = ctk.CTkTextbox(scroll, width=340, height=60, font=ctk.CTkFont(size=11))
                txt.grid(row=i, column=1, padx=8, pady=5, sticky="ew")
                if botella and botella.get(campo):
                    txt.insert("1.0", botella[campo])
                self._vars[campo] = txt
            else:
                var = StringVar(value=str(botella.get(campo, "") or "") if botella else "")
                self._vars[campo] = var
                ctk.CTkEntry(scroll, textvariable=var, font=ctk.CTkFont(size=11)).grid(
                    row=i, column=1, padx=8, pady=5, sticky="ew"
                )

        # Botones
        btn_f = ctk.CTkFrame(self, fg_color="transparent")
        btn_f.pack(pady=12)
        ctk.CTkButton(btn_f, text="💾 Guardar", width=130, height=36,
                      fg_color="#e94560", hover_color="#c73652",
                      command=self._guardar).pack(side="left", padx=8)
        ctk.CTkButton(btn_f, text="Cancelar", width=100, height=36,
                      fg_color="#333", command=self.destroy).pack(side="left", padx=8)

    def _sel_foto(self):
        path = filedialog.askopenfilename(
            title="Seleccionar foto",
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png"), ("Todos", "*.*")]
        )
        if path:
            self._nueva_foto = path
            foto_var = self._vars.get("foto_path")
            if isinstance(foto_var, StringVar):
                foto_var.set(path)

    def _guardar(self):
        datos = {}
        for campo, widget in self._vars.items():
            if isinstance(widget, StringVar):
                val = widget.get().strip()
                if campo in ("graduacion", "precio"):
                    try:
                        datos[campo] = float(val) if val else None
                    except ValueError:
                        messagebox.showerror("Error", f"'{campo}' debe ser número.")
                        return
                else:
                    datos[campo] = val or None
            elif isinstance(widget, ctk.CTkTextbox):
                val = widget.get("1.0", "end-1c").strip()
                datos[campo] = val or None

        if not datos.get("marca"):
            messagebox.showerror("Requerido", "La marca es obligatoria.")
            return

        # Copiar foto si se seleccionó una nueva
        if self._nueva_foto:
            ext = Path(self._nueva_foto).suffix.lower()
            marca_safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in (datos.get("marca") or "botella"))
            dest = os.path.join(self.fotos_path, f"{marca_safe}{ext}")
            shutil.copy2(self._nueva_foto, dest)
            datos["foto_path"] = dest

        if self.botella:
            self.db.actualizar_botella(self.botella["id"], datos)
        else:
            self.db.insertar_botella(datos)

        self.on_guardado()
        self.destroy()
