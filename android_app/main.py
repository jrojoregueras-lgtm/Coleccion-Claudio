"""
Botellitas Android — Kivy puro, permisos Android 11+, splash screen,
modo claro/oscuro, estadísticas, log de errores.
"""
import os, sys, json, traceback, threading
from datetime import datetime

# ── Plataforma ────────────────────────────────────────────────────────────────
try:
    from kivy.utils import platform
    IS_ANDROID = platform == 'android'
except Exception:
    IS_ANDROID = False

# ── Rutas ─────────────────────────────────────────────────────────────────────
def _get_dirs():
    if IS_ANDROID:
        try:
            from android.storage import app_storage_path
            internal = app_storage_path()
        except Exception:
            internal = '/data/data/org.botellitas/files'
        external = '/sdcard/Botellitas'
    else:
        base = os.path.join(os.path.expanduser('~'), 'Botellitas')
        internal = base
        external = base
    return internal, external

INTERNAL_DIR, EXTERNAL_DIR = _get_dirs()
DB_PATH     = os.path.join(INTERNAL_DIR, 'botellitas.db')
FOTOS_PATH  = os.path.join(EXTERNAL_DIR, 'fotos')
LOG_PATH    = os.path.join(INTERNAL_DIR, 'errores_android.log')
CFG_PATH    = os.path.join(INTERNAL_DIR, 'config.json')
SYNC_EXPORT = os.path.join(EXTERNAL_DIR, 'sync_export_android.json')

os.makedirs(INTERNAL_DIR, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── Logger ────────────────────────────────────────────────────────────────────
def log(msg):
    try:
        with open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

log("=== Arrancando Botellitas Android ===")

# ── Config/Tema ───────────────────────────────────────────────────────────────
def cargar_config():
    try:
        if os.path.exists(CFG_PATH):
            with open(CFG_PATH) as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def guardar_config(data):
    try:
        c = cargar_config(); c.update(data)
        with open(CFG_PATH, 'w') as f:
            json.dump(c, f)
    except Exception:
        pass

TEMAS = {
    'oscuro': dict(
        bg=(0.05,0.07,0.13,1), bg2=(0.09,0.13,0.24,1), bg3=(0.06,0.12,0.22,1),
        texto=(1,1,1,1), texto2=(0.7,0.7,0.7,1),
        acento=(0.91,0.27,0.38,1), acento2=(0.06,0.20,0.38,1),
        exito=(0.27,0.86,0.50,1), aviso=(0.98,0.75,0.15,1),
    ),
    'claro': dict(
        bg=(0.94,0.96,0.98,1), bg2=(1,1,1,1), bg3=(0.88,0.91,0.95,1),
        texto=(0.10,0.10,0.18,1), texto2=(0.35,0.35,0.45,1),
        acento=(0.91,0.27,0.38,1), acento2=(0.10,0.45,0.90,1),
        exito=(0.09,0.64,0.30,1), aviso=(0.80,0.50,0.05,1),
    ),
}

_cfg         = cargar_config()
_tema_nombre = _cfg.get('tema', 'oscuro')
C            = TEMAS[_tema_nombre]

# ── Permisos Android 11+ ──────────────────────────────────────────────────────
_permisos_ok = False

def pedir_permisos(callback=None):
    global _permisos_ok
    if not IS_ANDROID:
        _permisos_ok = True
        _crear_dirs_externos()
        if callback: callback(True)
        return
    try:
        from android.permissions import request_permissions, check_permission, Permission
        try:
            from jnius import autoclass
            Build = autoclass('android.os.Build')
            api   = Build.VERSION.SDK_INT
            log(f"API level: {api}")
            if api >= 30:
                Environment = autoclass('android.os.Environment')
                if Environment.isExternalStorageManager():
                    log("MANAGE_EXTERNAL_STORAGE ya concedido")
                    _permisos_ok = True
                    _crear_dirs_externos()
                    if callback: callback(True)
                    return
                Intent   = autoclass('android.content.Intent')
                Settings = autoclass('android.provider.Settings')
                Uri      = autoclass('android.net.Uri')
                PythonActivity = autoclass('org.kivy.android.PythonActivity')
                intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
                intent.setData(Uri.parse('package:org.botellitas'))
                PythonActivity.mActivity.startActivity(intent)
                log("Redirigido a Settings para MANAGE_EXTERNAL_STORAGE")
                _permisos_ok = True
                _crear_dirs_externos()
                if callback: callback(True)
                return
        except Exception as e:
            log(f"jnius error: {e}")

        def _cb(perms, results):
            global _permisos_ok
            ok = all(results) if results else False
            _permisos_ok = ok
            log(f"Permisos resultado: {ok}")
            if ok:
                _crear_dirs_externos()
            if callback: callback(ok)

        request_permissions([
            Permission.READ_EXTERNAL_STORAGE,
            Permission.WRITE_EXTERNAL_STORAGE,
        ], _cb)
    except Exception as e:
        log(f"Error permisos: {e}")
        _permisos_ok = False
        if callback: callback(False)

def _crear_dirs_externos():
    try:
        os.makedirs(EXTERNAL_DIR, exist_ok=True)
        os.makedirs(FOTOS_PATH,   exist_ok=True)
        log(f"Dirs externos OK: {EXTERNAL_DIR}")
    except Exception as e:
        log(f"No se pudo crear dir externo: {e}")

# ── Kivy config ───────────────────────────────────────────────────────────────
from kivy.config import Config
Config.set('kivy',    'log_level',    'warning')
Config.set('graphics','multisamples', '0')
Config.set('graphics','maxfps',       '60')

from kivy.app            import App
from kivy.uix.screenmanager import ScreenManager, Screen, FadeTransition
from kivy.uix.boxlayout     import BoxLayout
from kivy.uix.gridlayout    import GridLayout
from kivy.uix.scrollview    import ScrollView
from kivy.uix.label         import Label
from kivy.uix.button        import Button
from kivy.uix.textinput     import TextInput
from kivy.uix.image         import AsyncImage
from kivy.uix.popup         import Popup
from kivy.uix.widget        import Widget
from kivy.uix.progressbar   import ProgressBar
from kivy.metrics           import dp
from kivy.clock             import Clock
from kivy.core.window       import Window
from kivy.graphics          import Color, Rectangle

log("Kivy importado OK")

# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def con_fondo(w, clave='bg'):
    with w.canvas.before:
        col  = Color(*C[clave])
        rect = Rectangle(pos=w.pos, size=w.size)
    w.bind(pos=lambda *a: setattr(rect,'pos',w.pos),
           size=lambda *a: setattr(rect,'size',w.size))
    return w, col, rect

def mk_btn(txt, color_key='acento', **kw):
    return Button(text=txt, background_color=C[color_key],
                  background_normal='', size_hint_y=None,
                  height=dp(46), font_size=dp(14), color=C['texto'], **kw)

def mk_input(hint='', alto=44, multi=False):
    return TextInput(
        hint_text=hint, background_color=C['bg2'],
        foreground_color=C['texto'], hint_text_color=C['texto2'],
        cursor_color=C['texto'], size_hint_y=None,
        height=dp(alto), multiline=multi,
        font_size=dp(13), padding=[dp(10),dp(10)])

def popup_ok(msg, dur=2.0):
    p = Popup(title='✅', content=Label(text=msg, color=C['exito'],
              halign='center', text_size=(dp(260),None)),
              size_hint=(0.85,0.28), background_color=C['bg2'])
    Clock.schedule_once(lambda dt: p.dismiss(), dur)
    p.open()

def popup_err(msg):
    p = Popup(title='❌ Error', content=Label(text=msg, color=C['acento'],
              halign='center', text_size=(dp(260),None)),
              size_hint=(0.85,0.28), background_color=C['bg2'])
    Clock.schedule_once(lambda dt: p.dismiss(), 3)
    p.open()

def toolbar_w(titulo, nav=None, volver=None, extras=None):
    tb = BoxLayout(size_hint_y=None, height=dp(54),
                   padding=[dp(8),dp(6)], spacing=dp(8))
    con_fondo(tb, 'bg3')
    if volver and nav:
        b = Button(text='←', size_hint_x=None, width=dp(44),
                   background_color=C['acento2'], background_normal='',
                   font_size=dp(18), color=C['texto'])
        b.bind(on_release=lambda x: nav(volver))
        tb.add_widget(b)
    tb.add_widget(Label(text=titulo, font_size=dp(17),
                        bold=True, color=C['texto']))
    for e in (extras or []):
        tb.add_widget(e)
    return tb

def nav_bar(nav_fn, activa='galeria'):
    bar = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(1))
    con_fondo(bar, 'bg3')
    for ico, txt, dest in [('🍾','Galería','galeria'),
                             ('➕','Nueva','nueva'),
                             ('📊','Stats','stats'),
                             ('🔄','Sync','sync')]:
        c = C['acento'] if dest == activa else C['bg3']
        b = Button(text=f'{ico}\n{txt}', font_size=dp(10),
                   background_color=c, background_normal='',
                   color=C['texto'])
        b.bind(on_release=lambda x,d=dest: nav_fn(d))
        bar.add_widget(b)
    return bar

# ══════════════════════════════════════════════════════════════════════════════
# SPLASH
# ══════════════════════════════════════════════════════════════════════════════

class SplashScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation='vertical', padding=dp(40), spacing=dp(20))
        con_fondo(root)
        root.add_widget(Widget())
        root.add_widget(Label(text='🍾', font_size=dp(80),
                               size_hint_y=None, height=dp(100)))
        root.add_widget(Label(text='Botellitas', font_size=dp(32),
                               bold=True, color=C['texto'],
                               size_hint_y=None, height=dp(50)))
        root.add_widget(Label(text='Cargando…', font_size=dp(14),
                               color=C['texto2'],
                               size_hint_y=None, height=dp(30)))
        self._pb = ProgressBar(max=100, value=0,
                                size_hint_y=None, height=dp(6))
        root.add_widget(self._pb)
        root.add_widget(Widget())
        self.add_widget(root)

    def set_progreso(self, v):
        self._pb.value = v

# ══════════════════════════════════════════════════════════════════════════════
# GALERÍA
# ══════════════════════════════════════════════════════════════════════════════

class GaleriaScreen(Screen):
    def __init__(self, db, fotos_path, nav, **kw):
        super().__init__(**kw)
        self.db = db; self.fotos_path = fotos_path; self.nav = nav
        self._build()

    def _build(self):
        root = BoxLayout(orientation='vertical')
        con_fondo(root)

        # Botón tema
        btn_t = Button(text='☀️/🌙', size_hint_x=None, width=dp(56),
                       background_color=C['acento2'], background_normal='',
                       font_size=dp(13), color=C['texto'])
        btn_t.bind(on_release=lambda x: self._toggle_tema())

        root.add_widget(toolbar_w('🍾 Botellitas', extras=[btn_t]))

        self.search = mk_input(hint='🔍 Buscar por marca…')
        self.search.bind(text=lambda i,v: Clock.schedule_once(
            lambda dt: self._cargar(v.strip() or None), 0.35))
        root.add_widget(self.search)

        self.lbl_total = Label(text='', font_size=dp(11), color=C['texto2'],
                                size_hint_y=None, height=dp(22))
        root.add_widget(self.lbl_total)

        self.scroll = ScrollView()
        self.grid   = GridLayout(cols=2, spacing=dp(8), padding=dp(8),
                                  size_hint_y=None)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.add_widget(self.grid)
        root.add_widget(self.scroll)
        root.add_widget(nav_bar(self.nav, 'galeria'))
        self.add_widget(root)

    def on_enter(self):
        self._cargar()

    def _cargar(self, filtro=None):
        self.grid.clear_widgets()
        try:
            bots = self.db.listar_botellas(
                filtros={'marca': filtro} if filtro else None)
        except Exception as e:
            log(f"Error listando: {e}")
            bots = []
        self.lbl_total.text = f'{len(bots)} botella(s)'
        if not bots:
            self.grid.add_widget(Label(
                text='Sin botellas.\nImporta desde el PC.',
                color=C['texto2'], size_hint=(1,None), height=dp(100),
                halign='center', text_size=(Window.width-dp(20),None)))
            return
        for b in bots:
            self.grid.add_widget(self._tarjeta(b))

    def _tarjeta(self, b):
        btn = Button(background_color=C['bg2'], background_normal='',
                     size_hint=(None,None), size=(dp(160),dp(215)))
        btn.bind(on_release=lambda x,bid=b['id']: self.nav('detalle', bid=bid))
        lay = BoxLayout(orientation='vertical', padding=dp(4), spacing=dp(2))
        foto = b.get('foto_path')
        if foto and os.path.exists(foto):
            lay.add_widget(AsyncImage(source=foto, size_hint=(1,None),
                                       height=dp(148), allow_stretch=True,
                                       keep_ratio=True))
        else:
            lay.add_widget(Label(text='📷', font_size=dp(36), color=C['texto2'],
                                  size_hint=(1,None), height=dp(148)))
        lay.add_widget(Label(text=b.get('marca',''), font_size=dp(10),
                              color=C['texto'], size_hint=(1,None), height=dp(34),
                              text_size=(dp(152),None), halign='center'))
        tipo = b.get('tipo_licor','')
        if tipo:
            lay.add_widget(Label(text=tipo, font_size=dp(9), color=C['texto2'],
                                  size_hint=(1,None), height=dp(18)))
        btn.add_widget(lay)
        return btn

    def _toggle_tema(self):
        global C, _tema_nombre
        _tema_nombre = 'claro' if _tema_nombre == 'oscuro' else 'oscuro'
        C = TEMAS[_tema_nombre]
        guardar_config({'tema': _tema_nombre})
        popup_ok(f'Modo {_tema_nombre} activado.\nReinicia para aplicarlo.')

# ══════════════════════════════════════════════════════════════════════════════
# DETALLE
# ══════════════════════════════════════════════════════════════════════════════

class DetalleScreen(Screen):
    def __init__(self, db, fotos_path, nav, **kw):
        super().__init__(**kw)
        self.db = db; self.fotos_path = fotos_path; self.nav = nav
        self._build()

    def _build(self):
        self.root_l = BoxLayout(orientation='vertical')
        con_fondo(self.root_l)
        self.root_l.add_widget(
            toolbar_w('Detalle', nav=self.nav, volver='galeria'))
        self.scroll = ScrollView()
        self.cont   = BoxLayout(orientation='vertical', padding=dp(14),
                                 spacing=dp(6), size_hint_y=None)
        self.cont.bind(minimum_height=self.cont.setter('height'))
        self.scroll.add_widget(self.cont)
        self.root_l.add_widget(self.scroll)
        self.add_widget(self.root_l)

    def cargar(self, bid):
        b = self.db.obtener_botella(bid)
        if not b: return
        self.cont.clear_widgets()
        foto = b.get('foto_path')
        if foto and os.path.exists(foto):
            self.cont.add_widget(
                AsyncImage(source=foto, size_hint=(1,None), height=dp(270),
                           allow_stretch=True, keep_ratio=True))
        CAMPOS = [('Marca','marca'),('Destilería','destileria'),
                  ('País','pais'),('Tipo licor','tipo_licor'),
                  ('Envase','tipo_envase'),('Graduación','graduacion'),
                  ('Precio','precio'),('Fecha compra','fecha_compra'),
                  ('Descripción','descripcion'),('Notas','notas')]
        for etiq, campo in CAMPOS:
            val = b.get(campo)
            if val:
                row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
                row.add_widget(Label(text=f'[b]{etiq}[/b]', markup=True,
                    font_size=dp(11), color=C['acento2'], size_hint_x=0.38,
                    halign='right', text_size=(dp(130),None), valign='middle'))
                row.add_widget(Label(text=str(val), font_size=dp(12),
                    color=C['texto'], size_hint_x=0.62,
                    halign='left', text_size=(dp(210),None), valign='middle'))
                self.cont.add_widget(row)

# ══════════════════════════════════════════════════════════════════════════════
# NUEVA BOTELLA
# ══════════════════════════════════════════════════════════════════════════════

class NuevaScreen(Screen):
    def __init__(self, db, fotos_path, nav, **kw):
        super().__init__(**kw)
        self.db = db; self.fotos_path = fotos_path; self.nav = nav
        self._ws = {}; self._build()

    def _build(self):
        root = BoxLayout(orientation='vertical')
        con_fondo(root)
        root.add_widget(toolbar_w('➕ Nueva botella'))
        scroll = ScrollView()
        form = BoxLayout(orientation='vertical', padding=dp(14),
                          spacing=dp(6), size_hint_y=None)
        form.bind(minimum_height=form.setter('height'))
        CAMPOS = [('marca','Marca *',False),('destileria','Destilería',False),
                  ('pais','País',False),('tipo_licor','Tipo de licor',False),
                  ('tipo_envase','Tipo de envase',False),
                  ('graduacion','Graduación (%)',False),
                  ('precio','Precio (€)',False),
                  ('fecha_compra','Fecha de compra',False),
                  ('descripcion','Descripción',True),
                  ('notas','Notas personales',True)]
        for campo, hint, multi in CAMPOS:
            tf = mk_input(hint=hint, alto=70 if multi else 44, multi=multi)
            self._ws[campo] = tf
            form.add_widget(tf)
        btn = mk_btn('💾 GUARDAR')
        btn.bind(on_release=self._guardar)
        form.add_widget(btn)
        scroll.add_widget(form)
        root.add_widget(scroll)
        root.add_widget(nav_bar(self.nav, 'nueva'))
        self.add_widget(root)

    def _guardar(self, *a):
        datos = {}
        for campo, tf in self._ws.items():
            val = tf.text.strip()
            if campo in ('graduacion','precio'):
                try:
                    datos[campo] = float(val.replace(',','.')) if val else None
                except ValueError:
                    popup_err(f'"{campo}" debe ser número.'); return
            else:
                datos[campo] = val or None
        if not datos.get('marca'):
            popup_err('La Marca es obligatoria.'); return
        self.db.insertar_botella(datos)
        for tf in self._ws.values(): tf.text = ''
        popup_ok('✅ Botella guardada')
        self.nav('galeria')

# ══════════════════════════════════════════════════════════════════════════════
# ESTADÍSTICAS
# ══════════════════════════════════════════════════════════════════════════════

class StatsScreen(Screen):
    def __init__(self, db, nav, **kw):
        super().__init__(**kw)
        self.db = db; self.nav = nav; self._build()

    def _build(self):
        root = BoxLayout(orientation='vertical')
        con_fondo(root)
        root.add_widget(toolbar_w('📊 Estadísticas'))
        self.scroll = ScrollView()
        self.cont   = BoxLayout(orientation='vertical', padding=dp(16),
                                 spacing=dp(8), size_hint_y=None)
        self.cont.bind(minimum_height=self.cont.setter('height'))
        self.scroll.add_widget(self.cont)
        root.add_widget(self.scroll)
        root.add_widget(nav_bar(self.nav, 'stats'))
        self.add_widget(root)

    def on_enter(self):
        self.cont.clear_widgets()
        bots    = self.db.listar_botellas()
        total   = len(bots)
        grads   = [b['graduacion'] for b in bots if b.get('graduacion')]
        precios = [b['precio']     for b in bots if b.get('precio')]
        c_foto  = sum(1 for b in bots if b.get('foto_path') and
                      os.path.exists(b['foto_path']))

        resumen = [
            ('🍾 Total botellas',         str(total)),
            ('📷 Con foto',               f"{c_foto} ({int(c_foto/total*100) if total else 0}%)"),
            ('🌡️ Graduación media',       f"{sum(grads)/len(grads):.1f}%" if grads else "—"),
            ('💶 Precio medio',           f"{sum(precios)/len(precios):.2f}€" if precios else "—"),
            ('💰 Valor total colección',  f"{sum(precios):.2f}€" if precios else "—"),
        ]
        for tit, val in resumen:
            row = BoxLayout(size_hint_y=None, height=dp(46), padding=[dp(12),dp(4)])
            con_fondo(row, 'bg2')
            row.add_widget(Label(text=tit, font_size=dp(13), color=C['texto2'],
                                  size_hint_x=0.6, halign='left',
                                  text_size=(dp(200),None)))
            row.add_widget(Label(text=val, font_size=dp(15), color=C['acento'],
                                  bold=True, size_hint_x=0.4, halign='right',
                                  text_size=(dp(130),None)))
            self.cont.add_widget(row)

        from collections import Counter
        for titulo, campo in [('Top tipos de licor','tipo_licor'),
                               ('Top países','pais'),
                               ('Top destilerías','destileria')]:
            self.cont.add_widget(Label(
                text=f'── {titulo} ──', font_size=dp(12), color=C['texto2'],
                bold=True, size_hint_y=None, height=dp(30)))
            for nombre, cnt in Counter(
                b.get(campo) for b in bots if b.get(campo)
            ).most_common(6):
                row = BoxLayout(size_hint_y=None, height=dp(32),
                                padding=[dp(12),dp(2)])
                row.add_widget(Label(text=nombre, font_size=dp(12),
                    color=C['texto'], size_hint_x=0.75,
                    halign='left', text_size=(dp(220),None)))
                row.add_widget(Label(text=str(cnt), font_size=dp(12),
                    color=C['acento'], size_hint_x=0.25, halign='right'))
                self.cont.add_widget(row)

# ══════════════════════════════════════════════════════════════════════════════
# SYNC
# ══════════════════════════════════════════════════════════════════════════════

class SyncScreen(Screen):
    def __init__(self, db, nav, **kw):
        super().__init__(**kw)
        self.db = db; self.nav = nav; self._build()

    def _build(self):
        root = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        con_fondo(root)
        root.add_widget(toolbar_w('🔄 Sincronización USB'))
        root.add_widget(Label(
            text='Conecta el móvil al PC por USB.\n'
                 'Inicia la sync desde el PC Windows.\n\n'
                 'Pulsa el botón para exportar tus datos\n'
                 'y que el PC los pueda descargar:',
            font_size=dp(13), color=C['texto2'],
            size_hint_y=None, height=dp(120),
            halign='center', text_size=(Window.width-dp(40),None)))
        self.lbl = Label(text='', font_size=dp(13), color=C['exito'],
                          size_hint_y=None, height=dp(40))
        root.add_widget(self.lbl)
        btn = mk_btn('📤 Exportar datos al PC', 'acento2')
        btn.bind(on_release=lambda x: self._exportar())
        root.add_widget(btn)
        root.add_widget(Widget())
        root.add_widget(nav_bar(self.nav, 'sync'))
        self.add_widget(root)

    def _exportar(self):
        self.lbl.text = 'Exportando…'
        def _h():
            try:
                datos = self.db.exportar_todo()
                os.makedirs(os.path.dirname(SYNC_EXPORT), exist_ok=True)
                with open(SYNC_EXPORT, 'w', encoding='utf-8') as f:
                    json.dump(datos, f, ensure_ascii=False, indent=2)
                Clock.schedule_once(lambda dt: setattr(
                    self.lbl, 'text', f'✅ {len(datos)} registros exportados'))
            except Exception as e:
                Clock.schedule_once(lambda dt: setattr(
                    self.lbl, 'text', f'❌ {e}'))
        threading.Thread(target=_h, daemon=True).start()

# ══════════════════════════════════════════════════════════════════════════════
# APP
# ══════════════════════════════════════════════════════════════════════════════

class BotellitasApp(App):
    def build(self):
        log("build() iniciado")
        Window.clearcolor = C['bg']

        self.sm = ScreenManager(transition=FadeTransition(duration=0.12))
        splash  = SplashScreen(name='splash')
        self.sm.add_widget(splash)
        self.sm.current = 'splash'

        Clock.schedule_once(self._inicializar, 0.1)
        return self.sm

    def _inicializar(self, dt):
        splash = self.sm.get_screen('splash')
        splash.set_progreso(20)

        def _perm_cb(ok):
            log(f"Permisos: {ok}")
            Clock.schedule_once(lambda dt: self._continuar_init(splash), 0.2)

        pedir_permisos(callback=_perm_cb)

    def _continuar_init(self, splash):
        splash.set_progreso(50)
        try:
            from core.database import Database
            self.db = Database(DB_PATH)
            log(f"BD OK: {DB_PATH}")
        except Exception as e:
            log(f"ERROR BD: {e}\n{traceback.format_exc()}")
            err_lbl = Label(text=f'Error BD:\n{e}\n\nRevisa:\n{LOG_PATH}',
                           color=(1,0,0,1), halign='center')
            self.sm.add_widget(Screen(name='error'))
            self.sm.get_screen('error').add_widget(err_lbl)
            self.sm.current = 'error'
            return

        splash.set_progreso(75)

        def nav(destino, **kw):
            if destino == 'detalle' and 'bid' in kw:
                self.sm.get_screen('detalle').cargar(kw['bid'])
            self.sm.current = destino

        try:
            pantallas = [
                GaleriaScreen(name='galeria', db=self.db,
                              fotos_path=FOTOS_PATH, nav=nav),
                DetalleScreen(name='detalle', db=self.db,
                              fotos_path=FOTOS_PATH, nav=nav),
                NuevaScreen(  name='nueva',   db=self.db,
                              fotos_path=FOTOS_PATH, nav=nav),
                StatsScreen(  name='stats',   db=self.db, nav=nav),
                SyncScreen(   name='sync',    db=self.db, nav=nav),
            ]
            for p in pantallas:
                self.sm.add_widget(p)
                log(f"Pantalla '{p.name}' OK")
        except Exception as e:
            log(f"ERROR pantallas: {e}\n{traceback.format_exc()}")

        splash.set_progreso(100)
        Clock.schedule_once(lambda dt: setattr(self.sm, 'current', 'galeria'), 0.3)
        log("App lista")

    def on_start(self):
        log("on_start()")

    def on_stop(self):
        log("on_stop()")


if __name__ == '__main__':
    try:
        BotellitasApp().run()
    except Exception as e:
        log(f"CRASH: {e}\n{traceback.format_exc()}")
        raise
