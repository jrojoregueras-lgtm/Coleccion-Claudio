"""
Vista Importar desde Calibre — paginación, tarjetas foto+marca,
filtros en memoria, importación sin sobreescribir ediciones manuales.
"""
import os, sys, threading
from tkinter import filedialog, messagebox, StringVar, IntVar
from typing import List, Dict, Optional
import customtkinter as ctk
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from core.theme import get_tema
from core.calibre_importer import CalibreImporter

PAGE_SIZE   = 100
THUMB_W, THUMB_H = 110, 140
COLS        = 5


def _miniatura_pil(path: Optional[str]):
    """Carga miniatura rápida con PIL, sin caché CTk (para el hilo de carga)."""
    if not path or not os.path.exists(path):
        return None
    try:
        img = Image.open(path)
        img.thumbnail((THUMB_W, THUMB_H), Image.LANCZOS)
        return img
    except Exception:
        return None


class TarjetaImport(ctk.CTkFrame):
    """Tarjeta compacta: checkbox grande + foto + marca."""

    def __init__(self, master, libro: Dict, t: dict, **kw):
        super().__init__(master, corner_radius=8,
                         fg_color=t["bg_card"],
                         border_color=t["borde"], border_width=1, **kw)
        self.libro = libro
        self._build(t)

    def _build(self, t):
        self._var = IntVar(value=0)

        # Checkbox grande encima
        cb = ctk.CTkCheckBox(
            self, text="", variable=self._var,
            width=28, height=28,
            checkbox_width=24, checkbox_height=24,
            border_width=2,
            fg_color=t["acento"],
            hover_color=t["acento_hover"],
        )
        cb.pack(anchor="nw", padx=6, pady=(6, 2))

        # Imagen
        self._img_lbl = ctk.CTkLabel(
            self, text="📷",
            width=THUMB_W, height=THUMB_H,
            fg_color=t["bg_panel"],
            corner_radius=6,
            font=ctk.CTkFont(size=28),
        )
        self._img_lbl.pack(padx=6, pady=(0, 4))

        # Marca
        ctk.CTkLabel(
            self,
            text=self.libro.get("marca", ""),
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=t["texto"],
            wraplength=THUMB_W + 4,
        ).pack(padx=4, pady=(0, 2))

        # Badge estado
        ya_existe = self.libro.get("_ya_existe", False)
        badge_txt   = "✔ Existe" if ya_existe else "🆕 Nueva"
        badge_color = t["texto_sec"] if ya_existe else t["aviso"]
        ctk.CTkLabel(
            self, text=badge_txt,
            font=ctk.CTkFont(size=9),
            text_color=badge_color,
        ).pack(pady=(0, 6))

    def set_imagen(self, pil_img):
        if pil_img:
            ctkimg = ctk.CTkImage(
                light_image=pil_img, dark_image=pil_img,
                size=(THUMB_W, THUMB_H)
            )
            self._img_lbl.configure(image=ctkimg, text="")
            self._img_lbl._ctkimg = ctkimg  # evitar GC

    @property
    def seleccionado(self) -> bool:
        return bool(self._var.get())

    def seleccionar(self, valor: bool):
        self._var.set(1 if valor else 0)


class ImportarView(ctk.CTkFrame):
    def __init__(self, master, db, fotos_path: str, **kw):
        t = get_tema()
        super().__init__(master, corner_radius=0, fg_color=t["bg_principal"], **kw)
        self.db = db
        self.fotos_path = fotos_path
        self._calibre_path   = ""
        self._fotos_path_ext = ""
        self._todos_libros: List[Dict] = []      # todos leídos de Calibre
        self._libros_filtrados: List[Dict] = []  # tras aplicar filtros
        self._pagina_actual  = 0
        self._tarjetas: List[TarjetaImport] = []
        self._cargando = False
        self._importando = False
        self._stop_imgs = threading.Event()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build(t)

    # ── Construcción UI ──────────────────────────────────────────────────────

    def _build(self, t):
        # ── Cabecera ──
        cab = ctk.CTkFrame(self, fg_color=t["bg_panel"], corner_radius=0)
        cab.grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(cab, text="📥 Importar desde Calibre",
                     font=ctk.CTkFont(size=18, weight="bold"),
                     text_color=t["texto"]).pack(anchor="w", padx=20, pady=(14, 2))
        ctk.CTkLabel(cab,
                     text="1. Selecciona carpetas  →  2. Previsualizar  →  "
                          "3. Marca las que quieres  →  4. Importar",
                     font=ctk.CTkFont(size=11), text_color=t["texto_sec"]).pack(
                         anchor="w", padx=20, pady=(0, 10))

        # Rutas
        rutas = ctk.CTkFrame(cab, fg_color=t["bg_card"], corner_radius=8)
        rutas.pack(fill="x", padx=20, pady=(0, 10))
        rutas.grid_columnconfigure(1, weight=1)

        self._lbl_cal = self._fila_ruta(rutas, 0, "📚 Biblioteca Calibre:", self._sel_calibre)
        self._lbl_fot = self._fila_ruta(rutas, 1, "🖼️  Carpeta fotos:",      self._sel_fotos)

        # Botones acción
        acciones = ctk.CTkFrame(cab, fg_color="transparent")
        acciones.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkButton(acciones, text="🔍 Previsualizar lista",
                      width=180, height=34,
                      fg_color=t["acento2"], hover_color=t["acento2_hover"],
                      font=ctk.CTkFont(size=12),
                      command=self._previsualizar).pack(side="left", padx=(0, 8))

        ctk.CTkButton(acciones, text="✅ Seleccionar página",
                      width=160, height=34,
                      fg_color="#1a3a2a", hover_color="#255c40",
                      font=ctk.CTkFont(size=12),
                      command=lambda: self._toggle_pagina(True)).pack(side="left", padx=4)

        ctk.CTkButton(acciones, text="☐ Deseleccionar página",
                      width=170, height=34,
                      fg_color="#3a1a1a", hover_color="#5c2525",
                      font=ctk.CTkFont(size=12),
                      command=lambda: self._toggle_pagina(False)).pack(side="left", padx=4)

        ctk.CTkButton(acciones, text="✅✅ Todo",
                      width=80, height=34,
                      fg_color="#1a3a2a", hover_color="#255c40",
                      font=ctk.CTkFont(size=12),
                      command=lambda: self._toggle_todo(True)).pack(side="left", padx=4)

        ctk.CTkButton(acciones, text="☐☐ Nada",
                      width=80, height=34,
                      fg_color="#3a1a1a", hover_color="#5c2525",
                      font=ctk.CTkFont(size=12),
                      command=lambda: self._toggle_todo(False)).pack(side="left", padx=4)

        self._lbl_sel = ctk.CTkLabel(acciones, text="",
                                      font=ctk.CTkFont(size=11),
                                      text_color=t["texto_sec"])
        self._lbl_sel.pack(side="right", padx=12)

        # ── Filtros en memoria ──
        filtros_frame = ctk.CTkFrame(self, fg_color=t["bg_panel"], corner_radius=0)
        filtros_frame.grid(row=1, column=0, sticky="ew")
        filtros_frame.grid_columnconfigure((0,1,2,3), weight=1)

        self._var_tipo = StringVar()
        self._var_pais = StringVar()
        self._var_solo_nuevas = IntVar(value=0)
        self._var_busq = StringVar()

        for i, (lbl, var, campo) in enumerate([
            ("Tipo licor", self._var_tipo, "tipo_licor"),
            ("País",       self._var_pais, "pais"),
        ]):
            f = ctk.CTkFrame(filtros_frame, fg_color="transparent")
            f.grid(row=0, column=i, padx=8, pady=8, sticky="ew")
            ctk.CTkLabel(f, text=lbl, font=ctk.CTkFont(size=10),
                         text_color=t["texto_sec"]).pack(anchor="w")
            combo = ctk.CTkComboBox(f, variable=var, values=[""],
                                    width=150, height=26,
                                    font=ctk.CTkFont(size=11),
                                    command=lambda _: self._aplicar_filtros())
            combo.pack()
            setattr(self, f"_combo_{campo}", combo)

        # Búsqueda por marca
        f_busq = ctk.CTkFrame(filtros_frame, fg_color="transparent")
        f_busq.grid(row=0, column=2, padx=8, pady=8, sticky="ew")
        ctk.CTkLabel(f_busq, text="Buscar marca",
                     font=ctk.CTkFont(size=10), text_color=t["texto_sec"]).pack(anchor="w")
        self._var_busq.trace_add("write", lambda *a: self._aplicar_filtros())
        ctk.CTkEntry(f_busq, textvariable=self._var_busq,
                     width=150, height=26, font=ctk.CTkFont(size=11)).pack()

        ctk.CTkCheckBox(filtros_frame, text="Solo nuevas",
                        variable=self._var_solo_nuevas,
                        font=ctk.CTkFont(size=11), text_color=t["texto"],
                        command=self._aplicar_filtros).grid(
                            row=0, column=3, padx=12)

        # ── Área de tarjetas ──
        self.grid_rowconfigure(2, weight=1)
        self._area = ctk.CTkScrollableFrame(
            self, fg_color=t["bg_principal"], corner_radius=0)
        self._area.grid(row=2, column=0, sticky="nsew")
        self._area.grid_columnconfigure(list(range(COLS)), weight=1)

        # Placeholder inicial
        self._lbl_placeholder = ctk.CTkLabel(
            self._area,
            text="Selecciona la carpeta de Calibre y pulsa «Previsualizar lista»",
            font=ctk.CTkFont(size=14), text_color=t["texto_dim"],
        )
        self._lbl_placeholder.grid(row=0, column=0, columnspan=COLS, pady=60)

        # ── Paginación + botón importar ──
        bottom = ctk.CTkFrame(self, fg_color=t["bg_panel"], corner_radius=0)
        bottom.grid(row=3, column=0, sticky="ew")

        nav_frame = ctk.CTkFrame(bottom, fg_color="transparent")
        nav_frame.pack(side="left", padx=16, pady=8)

        self._btn_ant = ctk.CTkButton(nav_frame, text="◀ Anterior",
                                       width=100, height=32,
                                       fg_color=t["acento2"],
                                       hover_color=t["acento2_hover"],
                                       state="disabled",
                                       command=self._pagina_anterior)
        self._btn_ant.pack(side="left", padx=4)

        self._lbl_pagina = ctk.CTkLabel(nav_frame, text="",
                                         font=ctk.CTkFont(size=11),
                                         text_color=t["texto_sec"], width=120)
        self._lbl_pagina.pack(side="left", padx=8)

        self._btn_sig = ctk.CTkButton(nav_frame, text="Siguiente ▶",
                                       width=100, height=32,
                                       fg_color=t["acento2"],
                                       hover_color=t["acento2_hover"],
                                       state="disabled",
                                       command=self._pagina_siguiente)
        self._btn_sig.pack(side="left", padx=4)

        self._prog = ctk.CTkProgressBar(bottom, mode="indeterminate", width=160)
        self._prog.pack(side="left", padx=16, pady=12)
        self._prog.stop()

        self._lbl_estado = ctk.CTkLabel(bottom, text="",
                                         font=ctk.CTkFont(size=11),
                                         text_color=t["texto_sec"])
        self._lbl_estado.pack(side="left", padx=8)

        self._btn_importar = ctk.CTkButton(
            bottom, text="⬇️ Importar seleccionadas",
            width=210, height=38,
            fg_color=t["acento"], hover_color=t["acento_hover"],
            font=ctk.CTkFont(size=13, weight="bold"),
            state="disabled",
            command=self._importar,
        )
        self._btn_importar.pack(side="right", padx=16, pady=8)

    def _fila_ruta(self, parent, row, etiqueta, cmd):
        ctk.CTkLabel(parent, text=etiqueta, font=ctk.CTkFont(size=11),
                     text_color=get_tema()["texto_sec"]).grid(
                         row=row, column=0, padx=12, pady=6, sticky="w")
        lbl = ctk.CTkLabel(parent, text="No seleccionada",
                            font=ctk.CTkFont(size=11),
                            text_color=get_tema()["texto_dim"], anchor="w")
        lbl.grid(row=row, column=1, padx=8, sticky="ew")
        ctk.CTkButton(parent, text="Buscar…", width=85, height=26,
                      command=cmd).grid(row=row, column=2, padx=12, pady=6)
        return lbl

    def _sel_calibre(self):
        p = filedialog.askdirectory(title="Carpeta biblioteca Calibre")
        if p:
            self._calibre_path = p
            self._lbl_cal.configure(text=p, text_color=get_tema()["texto"])

    def _sel_fotos(self):
        p = filedialog.askdirectory(title="Carpeta con fotos por marca")
        if p:
            self._fotos_path_ext = p
            self._lbl_fot.configure(text=p, text_color=get_tema()["texto"])

    # ── Previsualización ─────────────────────────────────────────────────────

    def _previsualizar(self):
        if not self._calibre_path:
            messagebox.showwarning("Falta ruta", "Selecciona la carpeta de Calibre primero.")
            return
        if self._cargando:
            return
        self._cargando = True
        self._prog.start()
        self._estado("Leyendo biblioteca Calibre…")
        self._btn_importar.configure(state="disabled")

        def _hilo():
            try:
                imp = CalibreImporter(
                    self._calibre_path,
                    self._fotos_path_ext or self._calibre_path,
                    self.fotos_path,
                )
                libros = imp.leer_libros()
                marcas_local = set(self.db.valores_unicos("marca"))
                for l in libros:
                    l["_ya_existe"] = l["marca"] in marcas_local
                    l["_seleccionado"] = False   # ninguno seleccionado por defecto
                    l["_imp"] = imp              # referencia al importador
                self.after(0, lambda ll=libros: self._datos_listos(ll))
            except Exception as e:
                self.after(0, lambda: self._estado(f"✗ Error: {e}"))
                self.after(0, self._prog.stop)
                self._cargando = False

        threading.Thread(target=_hilo, daemon=True).start()

    def _datos_listos(self, libros: List[Dict]):
        self._prog.stop()
        self._cargando = False
        self._todos_libros = libros

        # Poblar combos de filtro
        tipos = sorted({l.get("tipo_licor") for l in libros if l.get("tipo_licor")})
        paises = sorted({l.get("pais") for l in libros if l.get("pais")})
        self._combo_tipo_licor.configure(values=[""] + tipos)
        self._combo_pais.configure(values=[""] + paises)

        self._aplicar_filtros()
        self._estado(f"✔ {len(libros)} botellas encontradas en Calibre")
        self._btn_importar.configure(state="normal")

    # ── Filtros en memoria ───────────────────────────────────────────────────

    def _aplicar_filtros(self, *_):
        tipo  = self._var_tipo.get()
        pais  = self._var_pais.get()
        busq  = self._var_busq.get().strip().lower()
        solo_nuevas = self._var_solo_nuevas.get()

        self._libros_filtrados = [
            l for l in self._todos_libros
            if (not tipo  or l.get("tipo_licor") == tipo)
            and (not pais  or l.get("pais") == pais)
            and (not busq  or busq in (l.get("marca") or "").lower())
            and (not solo_nuevas or not l.get("_ya_existe"))
        ]
        self._pagina_actual = 0
        self._renderizar_pagina()

    # ── Paginación ───────────────────────────────────────────────────────────

    def _renderizar_pagina(self):
        # Cancelar carga de imágenes anterior
        self._stop_imgs.set()
        self._stop_imgs = threading.Event()

        for w in self._area.winfo_children():
            w.destroy()
        self._tarjetas.clear()

        total   = len(self._libros_filtrados)
        n_pags  = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        inicio  = self._pagina_actual * PAGE_SIZE
        fin     = min(inicio + PAGE_SIZE, total)
        pagina  = self._libros_filtrados[inicio:fin]

        self._lbl_pagina.configure(
            text=f"Pág. {self._pagina_actual+1}/{n_pags}  ({total} total)")
        self._btn_ant.configure(
            state="normal" if self._pagina_actual > 0 else "disabled")
        self._btn_sig.configure(
            state="normal" if self._pagina_actual < n_pags - 1 else "disabled")

        if not pagina:
            ctk.CTkLabel(self._area, text="Sin resultados",
                         font=ctk.CTkFont(size=14),
                         text_color=get_tema()["texto_dim"]).grid(
                             row=0, column=0, columnspan=COLS, pady=60)
            self._actualizar_contador()
            return

        t = get_tema()
        for i, libro in enumerate(pagina):
            fila, col = divmod(i, COLS)
            tarjeta = TarjetaImport(self._area, libro=libro, t=t)
            tarjeta.grid(row=fila, column=col, padx=6, pady=6, sticky="nsew")
            # Restaurar estado de selección guardado en el libro
            tarjeta.seleccionar(libro.get("_seleccionado", False))
            # Al cambiar el check, guardar en el libro
            tarjeta._var.trace_add("write",
                lambda *a, l=libro, t=tarjeta: l.__setitem__("_seleccionado", t.seleccionado))
            self._tarjetas.append(tarjeta)

        self._actualizar_contador()

        # Cargar imágenes en segundo plano
        stop_event = self._stop_imgs
        threading.Thread(
            target=self._cargar_imgs_pagina,
            args=(pagina, self._tarjetas[:], stop_event),
            daemon=True
        ).start()

    def _cargar_imgs_pagina(self, pagina, tarjetas, stop_event):
        imp = pagina[0].get("_imp") if pagina else None
        for libro, tarjeta in zip(pagina, tarjetas):
            if stop_event.is_set():
                break
            foto_src = None
            if imp:
                try:
                    foto_src = imp.buscar_foto(
                        libro["marca"], libro.get("_calibre_path", ""))
                except Exception:
                    pass
            pil_img = _miniatura_pil(foto_src) if foto_src else None
            if not stop_event.is_set():
                self.after(0, lambda t=tarjeta, img=pil_img: t.set_imagen(img))

    def _pagina_anterior(self):
        self._pagina_actual -= 1
        self._renderizar_pagina()

    def _pagina_siguiente(self):
        self._pagina_actual += 1
        self._renderizar_pagina()

    # ── Selección ────────────────────────────────────────────────────────────

    def _toggle_pagina(self, valor: bool):
        for tarjeta in self._tarjetas:
            tarjeta.seleccionar(valor)
        self._actualizar_contador()

    def _toggle_todo(self, valor: bool):
        for libro in self._libros_filtrados:
            libro["_seleccionado"] = valor
        for tarjeta in self._tarjetas:
            tarjeta.seleccionar(valor)
        self._actualizar_contador()

    def _actualizar_contador(self):
        n = sum(1 for l in self._todos_libros if l.get("_seleccionado"))
        self._lbl_sel.configure(text=f"{n} seleccionada(s)")

    # ── Importación ──────────────────────────────────────────────────────────

    def _importar(self):
        if self._importando:
            return
        seleccionados = [l for l in self._todos_libros if l.get("_seleccionado")]
        if not seleccionados:
            messagebox.showwarning("Sin selección",
                                   "Marca al menos una botella antes de importar.")
            return
        if not messagebox.askyesno(
            "Confirmar importación",
            f"¿Importar {len(seleccionados)} botella(s) seleccionada(s)?\n\n"
            "• Los campos vacíos en tu BD se rellenarán con datos de Calibre.\n"
            "• Los campos que ya editaste manualmente NO se sobreescriben."
        ):
            return

        self._importando = True
        self._btn_importar.configure(state="disabled", text="Importando…")
        self._prog.configure(mode="determinate")
        self._prog.set(0)

        def _hilo():
            total = len(seleccionados)
            stats = {"importados": 0, "actualizados": 0, "sin_foto": 0, "errores": 0}
            imp = seleccionados[0].get("_imp") if seleccionados else None

            for idx, libro in enumerate(seleccionados):
                pct = (idx + 1) / total
                self.after(0, lambda p=pct: self._prog.set(p))
                self.after(0, lambda m=libro.get("marca",""), i=idx+1, tot=total:
                           self._estado(f"[{i}/{tot}] {m}"))
                try:
                    # Buscar si ya existe
                    existentes = self.db.listar_botellas({"marca": libro["marca"]})
                    existe = next((b for b in existentes
                                   if b["marca"] == libro["marca"]), None)

                    # Foto
                    foto_src = None
                    if imp:
                        foto_src = imp.buscar_foto(
                            libro["marca"], libro.get("_calibre_path", ""))
                    datos = {k: v for k, v in libro.items()
                             if not k.startswith("_")}
                    if foto_src:
                        datos["foto_path"] = imp.copiar_foto(foto_src, libro["marca"])
                    else:
                        stats["sin_foto"] += 1

                    if existe:
                        # ← Mejora L: solo rellenar campos vacíos
                        datos_parciales = {
                            k: v for k, v in datos.items()
                            if v is not None and not existe.get(k)
                        }
                        if datos_parciales:
                            self.db.actualizar_botella(existe["id"], datos_parciales)
                        stats["actualizados"] += 1
                    else:
                        self.db.insertar_botella(datos)
                        stats["importados"] += 1

                except Exception as e:
                    stats["errores"] += 1

            self.after(0, lambda s=stats: self._importacion_terminada(s))

        threading.Thread(target=_hilo, daemon=True).start()

    def _importacion_terminada(self, stats):
        self._prog.configure(mode="indeterminate")
        self._prog.stop()
        self._importando = False
        self._btn_importar.configure(state="normal", text="⬇️ Importar seleccionadas")

        # Actualizar badges de "ya existe"
        marcas_local = set(self.db.valores_unicos("marca"))
        for l in self._todos_libros:
            l["_ya_existe"] = l["marca"] in marcas_local

        self._estado(
            f"✅ Nuevas: {stats['importados']}  "
            f"Actualizadas: {stats['actualizados']}  "
            f"Sin foto: {stats['sin_foto']}  "
            f"Errores: {stats['errores']}"
        )
        self._renderizar_pagina()

    def _estado(self, msg: str):
        self._lbl_estado.configure(text=msg)
