"""
Pantalla Galería — Android
"""

from kivy.uix.screenmanager import Screen
from kivy.uix.image import AsyncImage
from kivy.metrics import dp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.label import MDLabel
from kivymd.uix.card import MDCard
from kivymd.uix.textfield import MDTextField
from kivymd.uix.button import MDIconButton, MDRaisedButton
from kivymd.uix.toolbar import MDTopAppBar
from kivy.uix.behaviors import ButtonBehavior
from kivy.graphics import Color, Rectangle
import os


class TarjetaAndroid(ButtonBehavior, MDCard):
    def __init__(self, botella, on_click, **kwargs):
        super().__init__(
            size_hint=(None, None),
            size=(dp(160), dp(220)),
            radius=[dp(10)],
            md_bg_color=(0.09, 0.13, 0.24, 1),
            **kwargs
        )
        self.botella = botella
        self.on_click_cb = on_click

        layout = MDBoxLayout(orientation="vertical", padding=dp(6), spacing=dp(4))

        foto = botella.get("foto_path")
        if foto and os.path.exists(foto):
            img = AsyncImage(source=foto, size_hint=(1, None), height=dp(150), allow_stretch=True)
        else:
            img = MDLabel(
                text="📷", halign="center",
                size_hint=(1, None), height=dp(150),
                font_style="H3",
            )
        layout.add_widget(img)

        layout.add_widget(MDLabel(
            text=botella.get("marca", ""),
            halign="center",
            font_style="Caption",
            size_hint=(1, None),
            height=dp(30),
        ))
        self.add_widget(layout)

    def on_release(self):
        self.on_click_cb(self.botella["id"])


class GaleriaScreen(Screen):
    def __init__(self, db, fotos_path, on_detalle, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.fotos_path = fotos_path
        self.on_detalle = on_detalle
        self._filtros = {}
        self._build()
        self.cargar()

    def _build(self):
        root = MDBoxLayout(orientation="vertical")

        # Toolbar
        self.toolbar = MDTopAppBar(title="🍾 Botellitas")
        root.add_widget(self.toolbar)

        # Buscador rápido
        self.search = MDTextField(
            hint_text="Buscar por marca…",
            size_hint=(1, None), height=dp(46),
        )
        self.search.bind(text=lambda inst, val: self._buscar(val))
        root.add_widget(self.search)

        # Grid de tarjetas
        scroll = MDScrollView()
        self.grid = MDGridLayout(
            cols=2, spacing=dp(10), padding=dp(10),
            size_hint_y=None,
        )
        self.grid.bind(minimum_height=self.grid.setter("height"))
        scroll.add_widget(self.grid)
        root.add_widget(scroll)

        self.add_widget(root)

    def cargar(self, filtros=None):
        self.grid.clear_widgets()
        botellas = self.db.listar_botellas(filtros=filtros)
        for b in botellas:
            tarjeta = TarjetaAndroid(b, on_click=self.on_detalle)
            self.grid.add_widget(tarjeta)

        if not botellas:
            self.grid.add_widget(MDLabel(
                text="Sin resultados", halign="center",
                size_hint=(1, None), height=dp(80),
            ))

    def _buscar(self, texto):
        if texto.strip():
            self.cargar(filtros={"marca": texto.strip()})
        else:
            self.cargar()

    def on_enter(self):
        self.cargar()
