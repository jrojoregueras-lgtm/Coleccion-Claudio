"""
Vista Formulario — Añadir / Editar botella.
Gestiona duplicados, desplegables con "Otro" y selección manual de foto.
"""

import os
from tkinter import filedialog, messagebox, StringVar
from typing import Optional, Callable, Dict
import customtkinter as ctk
from PIL import Image
import shutil
from pathlib import Path


CAMPOS = [
    ("marca",        "Marca *",          True),
    ("destileria",   "Destilería",       False),
    ("pais",         "País",             False),
    ("tipo_licor",   "Tipo de licor",    False),
    ("tipo_envase",  "Tipo de envase",   False),
    ("graduacion",   "Graduación (%)",   False),
    ("precio",       "Precio (€)",       False),
    ("fecha_compra", "Fecha de compra (DD/MM/AAAA)", False),
]

CAMPOS_CON_COMBO = {"destileria", "pais", "tipo_licor", "tipo_envase", "marca"}


class FormularioView(ctk.CTkFrame):
    def __init__(
        self,
        master,
        db,
        fotos_path: str,
        botella_existente: Optional[Dict] = None,
        on_guardado: Optional[Callable] = None,
        **kwargs,
    ):
        super().__init__(master, corner_radius=0, fg_color="transparent", **kwargs)
        self.db = db
        self.fotos_path = fotos_path
        self.botella = botella_existente
        self.on_guardado = on_guardado
        self._nueva_foto_path: Optional[str] = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build()
        if botella_existente:
            self._rellenar_datos(botella_existente)

    def _build(self):
        titulo = "✏️ Editar botella" if self.botella else "➕ Nueva botella"
        scroll = ctk.CTkScrollableFrame(self, fg_color="#0d0d1a")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            scroll, text=titulo,
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="white",
        ).grid(row=0, column=0, columnspan=2, pady=(20, 16), padx=24, sticky="w")

        self._entradas: Dict[str, ctk.CTkEntry | ctk.CTkComboBox] = {}
        self._vars: Dict[str, StringVar] = {}

        for i, (campo, etiqueta, requerido) in enumerate(CAMPOS):
            fila = i + 1
            ctk.CTkLabel(
                scroll, text=etiqueta,
                font=ctk.CTkFont(size=12),
                text_color="#ccc",
            ).grid(row=fila, column=0, padx=(24, 8), pady=6, sticky="w")

            var = StringVar()
            self._vars[campo] = var

            if campo in CAMPOS_CON_COMBO:
                opciones = [""] + self.db.valores_unicos(campo) + ["— Otro —"]
                widget = ctk.CTkComboBox(
                    scroll, variable=var, values=opciones,
                    width=340, height=36,
                    font=ctk.CTkFont(size=12),
                    command=lambda val, c=campo: self._on_combo_change(c, val),
                )
            else:
                widget = ctk.CTkEntry(
                    scroll, textvariable=var,
                    width=340, height=36,
                    font=ctk.CTkFont(size=12),
                    placeholder_text=etiqueta,
                )
            widget.grid(row=fila, column=1, padx=(0, 24), pady=6, sticky="w")
            self._entradas[campo] = widget

        # Descripción / notas
        row_desc = len(CAMPOS) + 1
        ctk.CTkLabel(scroll, text="Descripción", font=ctk.CTkFont(size=12),
                     text_color="#ccc").grid(row=row_desc, column=0, padx=(24, 8), pady=6, sticky="nw")
        self._desc = ctk.CTkTextbox(scroll, width=340, height=80, font=ctk.CTkFont(size=12))
        self._desc.grid(row=row_desc, column=1, padx=(0, 24), pady=6, sticky="w")

        row_notas = row_desc + 1
        ctk.CTkLabel(scroll, text="Notas personales", font=ctk.CTkFont(size=12),
                     text_color="#ccc").grid(row=row_notas, column=0, padx=(24, 8), pady=6, sticky="nw")
        self._notas = ctk.CTkTextbox(scroll, width=340, height=60, font=ctk.CTkFont(size=12))
        self._notas.grid(row=row_notas, column=1, padx=(0, 24), pady=6, sticky="w")

        # Foto
        row_foto = row_notas + 1
        ctk.CTkLabel(scroll, text="Foto", font=ctk.CTkFont(size=12),
                     text_color="#ccc").grid(row=row_foto, column=0, padx=(24, 8), pady=6, sticky="nw")

        foto_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        foto_frame.grid(row=row_foto, column=1, padx=(0, 24), pady=6, sticky="w")

        self._img_preview = ctk.CTkLabel(
            foto_frame, text="Sin foto", width=120, height=150,
            fg_color="#1e3a5f", corner_radius=8,
        )
        self._img_preview.pack(side="left")

        btn_frame = ctk.CTkFrame(foto_frame, fg_color="transparent")
        btn_frame.pack(side="left", padx=12, anchor="n")

        ctk.CTkButton(
            btn_frame, text="📁 Seleccionar foto",
            width=160, height=32,
            command=self._seleccionar_foto,
        ).pack(pady=4)

        self._lbl_foto = ctk.CTkLabel(
            btn_frame, text="", font=ctk.CTkFont(size=10),
            text_color="#888", wraplength=160,
        )
        self._lbl_foto.pack()

        # Botones guardado / cancelar
        row_btns = row_foto + 1
        btn_panel = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_panel.grid(row=row_btns, column=0, columnspan=2, pady=24)

        ctk.CTkButton(
            btn_panel, text="💾 Guardar",
            width=140, height=40,
            fg_color="#e94560", hover_color="#c73652",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._guardar,
        ).pack(side="left", padx=8)

        if self.botella:
            ctk.CTkButton(
                btn_panel, text="🗑️ Eliminar",
                width=140, height=40,
                fg_color="#6b2121", hover_color="#8b2e2e",
                font=ctk.CTkFont(size=13),
                command=self._eliminar,
            ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_panel, text="Cancelar",
            width=100, height=40,
            fg_color="#333", hover_color="#555",
            command=self.on_guardado,
        ).pack(side="left", padx=8)

    def _rellenar_datos(self, b: Dict):
        for campo, var in self._vars.items():
            val = b.get(campo)
            if val is not None:
                var.set(str(val))

        if b.get("descripcion"):
            self._desc.insert("1.0", b["descripcion"])
        if b.get("notas"):
            self._notas.insert("1.0", b["notas"])
        if b.get("foto_path"):
            self._actualizar_preview(b["foto_path"])
            self._lbl_foto.configure(text=os.path.basename(b["foto_path"]))

    def _on_combo_change(self, campo: str, valor: str):
        if valor == "— Otro —":
            dialogo = _DialogoTextoLibre(self, titulo=f"Nuevo valor para {campo}")
            self.wait_window(dialogo)
            if dialogo.resultado:
                # Verificar duplicado
                if self.db.buscar_duplicado(campo, dialogo.resultado):
                    if not messagebox.askyesno(
                        "Valor existente",
                        f"'{dialogo.resultado}' ya existe. ¿Deseas reutilizarlo?"
                    ):
                        return
                self._vars[campo].set(dialogo.resultado)
            else:
                self._vars[campo].set("")

    def _seleccionar_foto(self):
        path = filedialog.askopenfilename(
            title="Seleccionar foto",
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png"), ("Todos", "*.*")]
        )
        if path:
            self._nueva_foto_path = path
            self._actualizar_preview(path)
            self._lbl_foto.configure(text=os.path.basename(path))

    def _actualizar_preview(self, path: str):
        try:
            from PIL import Image
            img = Image.open(path)
            img.thumbnail((120, 150), Image.LANCZOS)
            ctkimg = ctk.CTkImage(light_image=img, dark_image=img, size=(120, 150))
            self._img_preview.configure(image=ctkimg, text="")
            self._img_preview._image = ctkimg  # evitar GC
        except Exception:
            self._img_preview.configure(text="❌ Error imagen")

    def _guardar(self):
        datos = {}
        for campo, var in self._vars.items():
            val = var.get().strip()
            if campo in ("graduacion", "precio"):
                try:
                    datos[campo] = float(val) if val else None
                except ValueError:
                    messagebox.showerror("Error", f"El campo '{campo}' debe ser un número.")
                    return
            else:
                datos[campo] = val if val else None

        if not datos.get("marca"):
            messagebox.showerror("Campo requerido", "La Marca es obligatoria.")
            return

        datos["descripcion"] = self._desc.get("1.0", "end-1c").strip() or None
        datos["notas"] = self._notas.get("1.0", "end-1c").strip() or None

        # Copiar foto al directorio de la app
        if self._nueva_foto_path:
            ext = Path(self._nueva_foto_path).suffix.lower()
            marca_safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in (datos.get("marca") or "botella"))
            dest_nombre = f"{marca_safe}{ext}"
            dest_path = os.path.join(self.fotos_path, dest_nombre)
            shutil.copy2(self._nueva_foto_path, dest_path)
            datos["foto_path"] = dest_path
        elif self.botella:
            datos["foto_path"] = self.botella.get("foto_path")

        if self.botella:
            self.db.actualizar_botella(self.botella["id"], datos)
            messagebox.showinfo("Guardado", "Botella actualizada correctamente.")
        else:
            self.db.insertar_botella(datos)
            messagebox.showinfo("Guardado", "Botella añadida correctamente.")

        if self.on_guardado:
            self.on_guardado()

    def _eliminar(self):
        if messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar la botella '{self.botella.get('marca')}'?\nEsta acción no se puede deshacer."
        ):
            self.db.eliminar_botella(self.botella["id"])
            messagebox.showinfo("Eliminado", "Botella eliminada.")
            if self.on_guardado:
                self.on_guardado()


class _DialogoTextoLibre(ctk.CTkToplevel):
    def __init__(self, parent, titulo: str):
        super().__init__(parent)
        self.title(titulo)
        self.geometry("340x140")
        self.resizable(False, False)
        self.grab_set()
        self.resultado = None

        ctk.CTkLabel(self, text=f"Introduce el nuevo valor:", font=ctk.CTkFont(size=12)).pack(pady=(16, 6))
        self._entry = ctk.CTkEntry(self, width=260, height=34)
        self._entry.pack(pady=4)
        self._entry.bind("<Return>", lambda e: self._ok())

        btn_f = ctk.CTkFrame(self, fg_color="transparent")
        btn_f.pack(pady=10)
        ctk.CTkButton(btn_f, text="Aceptar", width=100, command=self._ok).pack(side="left", padx=6)
        ctk.CTkButton(btn_f, text="Cancelar", width=100, fg_color="#555",
                      command=self.destroy).pack(side="left", padx=6)

    def _ok(self):
        self.resultado = self._entry.get().strip()
        self.destroy()
