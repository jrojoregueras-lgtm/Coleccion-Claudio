# 🍾 Botellitas — Gestión de Colección de Licores

Aplicación multiplataforma para catalogar y gestionar tu colección personal de botellas de licor.
Funciona completamente **offline**, con sincronización entre PC Windows y móvil Android por cable USB.

---

## Características

- **Galería visual** en cuadrícula con fotos de cada botella
- **Filtros múltiples** simultáneos (marca, país, tipo, destilería, graduación…)
- **Importación desde Calibre** con detección automática de novedades
- **Sincronización USB bidireccional** entre Windows y Android
- **Copias de seguridad** con un clic (BD + fotos)
- **Edición completa** de todos los campos, incluida la foto
- Base de datos local SQLite — **nunca en la nube**

---

## Campos de cada botella

| Campo          | Descripción                         |
|----------------|-------------------------------------|
| Marca          | Nombre de la botella                |
| Destilería     | Productor / bodega                  |
| País           | País de origen                      |
| Tipo de licor  | Whisky, Ron, Gin, Vodka…            |
| Tipo de envase | Forma de la botella                 |
| Graduación (%) | Alcohol por volumen                 |
| Descripción    | Características organolépticas      |
| Precio (€)     | Precio de adquisición               |
| Fecha de compra| Fecha DD/MM/AAAA                    |
| Notas          | Notas personales                    |
| Foto           | Imagen asociada                     |

---

## Instalación — Windows

### Opción A: Ejecutable directo (recomendada)

1. Descarga `Botellitas.exe` de la carpeta `dist/`
2. Ejecuta `Botellitas.exe` — no requiere instalación
3. Los datos se guardan en `C:\Users\TuUsuario\Botellitas\`

### Opción B: Desde código fuente

```bash
# 1. Instalar Python 3.11+
# 2. Instalar dependencias
pip install -r requirements_windows.txt

# 3. Ejecutar
python windows_app/main.py

# 4. (Opcional) Generar .exe
python build_windows.py
```

### Configurar sincronización USB (ADB)

Para usar la sincronización con Android:

1. Descarga **Android Platform Tools** desde:
   https://developer.android.com/tools/releases/platform-tools
2. Extrae y copia `adb.exe`, `AdbWinApi.dll` y `AdbWinUsbApi.dll` a la carpeta `adb/` del proyecto
3. La app detectará ADB automáticamente

---

## Instalación — Android

### Opción A: APK directo

1. En el móvil: Ajustes → Seguridad → Activar **"Fuentes desconocidas"**
2. Copia `Botellitas.apk` al móvil
3. Abre el archivo APK e instala
4. Activa **Depuración USB** en Ajustes → Opciones de desarrollador

### Opción B: Compilar desde fuente

```bash
# Requiere Linux o WSL con buildozer instalado
cd android_app
pip install buildozer
buildozer android debug deploy run
```

---

## Importación desde Calibre

1. Abre la app Windows → **"Importar Calibre"**
2. Selecciona la carpeta raíz de tu biblioteca Calibre (contiene `metadata.db`)
3. Selecciona la carpeta con fotos organizadas por marca
4. Haz clic en **"Detectar novedades"** para ver qué hay nuevo
5. Elige el límite (0 = todo) y haz clic en **"Importar ahora"**

### Estructura de carpetas de fotos esperada

```
📁 MisFotos/
├── 📁 Macallan/
│   └── Macallan.jpg          ← nombre igual al de la carpeta
├── 📁 Glenfiddich/
│   └── Glenfiddich.jpg
└── 📁 Hendricks/
    └── Hendricks.jpg
```

Si no se encuentra la foto automáticamente, puedes asignarla manualmente editando la botella.

### Mapeo de campos Calibre → Botellitas

| Campo Calibre | Campo Botellitas |
|---------------|-----------------|
| Título        | Marca           |
| BODEGAS       | Destilería      |
| país          | País            |
| botella tipo  | Tipo de envase  |
| GRADUACION    | Graduación      |
| Caracterís    | Descripción     |
| Tags          | Tipo de licor   |

---

## Sincronización USB

1. Conecta el móvil Android al PC por cable USB
2. En el móvil: acepta el diálogo de **"Permitir depuración USB"**
3. En la app Windows → **"Sincronizar USB"** → haz clic en **"Iniciar sincronización"**
4. La app detecta automáticamente la conexión del móvil

**Resolución de conflictos:** Si el mismo registro fue modificado en ambos dispositivos,
gana la versión con la fecha de modificación más reciente.

---

## Copias de seguridad

- **Crear backup:** Menú → "Copias de seguridad" → "Crear copia"
  El archivo se guarda en `~/Botellitas/backups/` con timestamp automático.
- **Restaurar:** Selecciona un backup de la lista y haz clic en "Restaurar"
- **Restaurar desde otro equipo:** Usa "Restaurar desde archivo…" para seleccionar cualquier zip

---

## Estructura del proyecto

```
botellitas/
├── core/                   ← Lógica compartida
│   ├── database.py         ← BD SQLite y CRUD
│   ├── calibre_importer.py ← Importación desde Calibre
│   └── sync_manager.py     ← Sync USB y backups
├── windows_app/            ← App Windows (CustomTkinter)
│   ├── main.py
│   └── views/
│       ├── main_window.py
│       ├── galeria_view.py
│       ├── formulario_view.py
│       ├── importar_view.py
│       ├── sync_view.py
│       ├── backup_view.py
│       └── editar_bd_view.py
├── android_app/            ← App Android (Kivy + KivyMD)
│   ├── main.py
│   ├── buildozer.spec
│   └── views/
│       ├── galeria_screen.py
│       └── screens.py
├── build_windows.py        ← Script empaquetado .exe
├── requirements_windows.txt
└── README.md
```

---

## Datos almacenados en

| Plataforma | Ubicación                          |
|------------|------------------------------------|
| Windows    | `C:\Users\<usuario>\Botellitas\`   |
| Android    | `/sdcard/Botellitas/`              |

---

## Tecnologías

- **Python 3.11+** — lenguaje principal compartido
- **SQLite** — base de datos local sin servidor
- **CustomTkinter** — interfaz Windows moderna
- **Kivy + KivyMD** — interfaz Android nativa
- **ADB** — comunicación USB Android↔Windows
- **Pillow** — gestión de imágenes y miniaturas
- **PyInstaller** — empaquetado Windows sin dependencias externas
- **Buildozer** — empaquetado Android APK

---

## Preguntas frecuentes

**¿Mis datos van a internet alguna vez?**
No. Todo funciona localmente. No hay servidores, no hay nube.

**¿Puedo usar la app sin el móvil?**
Sí. La app Windows funciona de forma completamente independiente.

**¿Qué pasa si pierdo el móvil?**
Los datos están en el PC. Restaura desde un backup en el nuevo dispositivo.

**¿Se pueden tener más de 1000 botellas?**
Sí. La BD usa índices optimizados y la galería carga imágenes de forma lazy.
