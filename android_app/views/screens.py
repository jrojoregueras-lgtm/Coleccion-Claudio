"""
Pantallas Detalle, Nueva botella y Sync — Android
"""

import os
import json
import threading
from kivy.uix.screenmanager import Screen
from kivy.uix.image import AsyncImage
from kivy.metrics import dp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.label import MDLabel
from kivymd.uix.button import MDRaisedButton, MDFlatButton
from kivymd.uix.toolbar import MDTopAppBar
from kivymd.uix.textfield import MDTextField
from kivymd.uix.progressindicator import MDCircularProgressIndicator
from kivymd.uix.snackbar import Snackbar


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA DETALLE
# ─────────────────────────────────────────────────────────────────────────────

class DetalleScreen(Screen):
    def __init__(self, db, fotos_path, on_volver, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.fotos_path = fotos_path
        self.on_volver = on_volver
        self._botella = None
        self._build()

    def _build(self):
        root = MDBoxLayout(orientation="vertical")

        self.toolbar = MDTopAppBar(
            title="Detalle",
            left_action_items=[["arrow-left", lambda x: self.on_volver()]],
        )
        root.add_widget(self.toolbar)

        scroll = MDScrollView()
        self.contenido = MDBoxLayout(
            orientation="vertical",
            padding=dp(16), spacing=dp(8),
            size_hint_y=None,
        )
        self.contenido.bind(minimum_height=self.contenido.setter("height"))
        scroll.add_widget(self.contenido)
        root.add_widget(scroll)

        self.add_widget(root)

    def cargar(self, botella_id: int):
        self._botella = self.db.obtener_botella(botella_id)
        self.contenido.clear_widgets()
        if not self._botella:
            return

        b = self._botella

        # Foto
        foto = b.get("foto_path")
        if foto and os.path.exists(foto):
            self.contenido.add_widget(
                AsyncImage(source=foto, size_hint=(1, None), height=dp(280), allow_stretch=True)
            )

        # Campos
        CAMPOS_DISPLAY = [
            ("Marca",        "marca"),
            ("Destilería",   "destileria"),
            ("País",         "pais"),
            ("Tipo de licor","tipo_licor"),
            ("Tipo de envase","tipo_envase"),
            ("Graduación",   "graduacion"),
            ("Precio",       "precio"),
            ("Fecha compra", "fecha_compra"),
            ("Descripción",  "descripcion"),
            ("Notas",        "notas"),
        ]
        for etiqueta, campo in CAMPOS_DISPLAY:
            val = b.get(campo)
            if val:
                box = MDBoxLayout(orientation="vertical", size_hint=(1, None), height=dp(50))
                box.add_widget(MDLabel(text=etiqueta, font_style="Caption", text_color=(0.6, 0.6, 0.8, 1)))
                box.add_widget(MDLabel(text=str(val), font_style="Body1"))
                self.contenido.add_widget(box)


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA NUEVA BOTELLA
# ─────────────────────────────────────────────────────────────────────────────

class NuevaScreen(Screen):
    def __init__(self, db, fotos_path, on_guardado, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.fotos_path = fotos_path
        self.on_guardado = on_guardado
        self._campos = {}
        self._build()

    def _build(self):
        root = MDBoxLayout(orientation="vertical")

        self.toolbar = MDTopAppBar(title="➕ Nueva botella")
        root.add_widget(self.toolbar)

        scroll = MDScrollView()
        form = MDBoxLayout(
            orientation="vertical",
            padding=dp(16), spacing=dp(10),
            size_hint_y=None,
        )
        form.bind(minimum_height=form.setter("height"))

        CAMPOS_FORM = [
            ("marca",        "Marca *",           True),
            ("destileria",   "Destilería",         False),
            ("pais",         "País",               False),
            ("tipo_licor",   "Tipo de licor",      False),
            ("tipo_envase",  "Tipo de envase",     False),
            ("graduacion",   "Graduación (%)",     False),
            ("precio",       "Precio (€)",         False),
            ("fecha_compra", "Fecha de compra",    False),
            ("descripcion",  "Descripción",        False),
            ("notas",        "Notas personales",   False),
        ]

        for campo, etiqueta, req in CAMPOS_FORM:
            tf = MDTextField(
                hint_text=etiqueta,
                size_hint=(1, None),
                height=dp(52),
                required=req,
            )
            self._campos[campo] = tf
            form.add_widget(tf)

        btn = MDRaisedButton(
            text="💾 GUARDAR",
            size_hint=(1, None), height=dp(48),
            md_bg_color=(0.91, 0.27, 0.38, 1),
            on_release=lambda x: self._guardar(),
        )
        form.add_widget(btn)

        scroll.add_widget(form)
        root.add_widget(scroll)
        self.add_widget(root)

    def _guardar(self):
        datos = {}
        for campo, tf in self._campos.items():
            val = tf.text.strip()
            if campo in ("graduacion", "precio"):
                try:
                    datos[campo] = float(val) if val else None
                except ValueError:
                    Snackbar(text=f"'{campo}' debe ser un número").open()
                    return
            else:
                datos[campo] = val or None

        if not datos.get("marca"):
            Snackbar(text="La Marca es obligatoria").open()
            return

        self.db.insertar_botella(datos)
        Snackbar(text="✅ Botella guardada").open()

        for tf in self._campos.values():
            tf.text = ""

        self.on_guardado()


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA SYNC (Android exporta su BD para que el PC la descargue)
# ─────────────────────────────────────────────────────────────────────────────

ANDROID_EXPORT_PATH = "/sdcard/Botellitas/sync_export_android.json"


class SyncScreen(Screen):
    def __init__(self, db, on_volver, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.on_volver = on_volver
        self._build()

    def _build(self):
        root = MDBoxLayout(orientation="vertical")

        toolbar = MDTopAppBar(title="🔄 Sincronización USB")
        root.add_widget(toolbar)

        content = MDBoxLayout(
            orientation="vertical",
            padding=dp(24), spacing=dp(16),
        )

        content.add_widget(MDLabel(
            text="Conecta el móvil al PC por USB.\nLa sincronización se inicia desde el ordenador.\n\n"
                 "Puedes exportar tus datos locales manualmente si es necesario:",
            halign="center",
            size_hint=(1, None), height=dp(120),
        ))

        self._lbl_estado = MDLabel(
            text="", halign="center",
            size_hint=(1, None), height=dp(40),
        )
        content.add_widget(self._lbl_estado)

        content.add_widget(MDRaisedButton(
            text="📤 Exportar datos al PC",
            size_hint=(1, None), height=dp(48),
            on_release=lambda x: self._exportar(),
        ))

        root.add_widget(content)
        self.add_widget(root)

    def _exportar(self):
        def _hilo():
            try:
                datos = self.db.exportar_todo()
                with open(ANDROID_EXPORT_PATH, "w", encoding="utf-8") as f:
                    json.dump(datos, f, ensure_ascii=False, indent=2)
                from kivy.clock import Clock
                Clock.schedule_once(lambda dt: self._lbl_estado.__setattr__(
                    "text", f"✅ Exportados {len(datos)} registros"
                ))
            except Exception as e:
                from kivy.clock import Clock
                Clock.schedule_once(lambda dt: self._lbl_estado.__setattr__(
                    "text", f"❌ Error: {e}"
                ))

        threading.Thread(target=_hilo, daemon=True).start()
        self._lbl_estado.text = "Exportando…"
