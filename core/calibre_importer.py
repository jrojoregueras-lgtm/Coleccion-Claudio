"""
Importador desde Calibre — Botellitas
Lee la biblioteca Calibre (metadata.db) y carpetas de portadas.

Estructura real confirmada del metadata.db:
- custom_column_1 (BODEGA): acceso directo via book FK
- custom_column_2 (caracterís): many-to-many via books_custom_column_2_link
- custom_column_3 (pais): many-to-many via books_custom_column_3_link
- custom_column_4 (botella tipo): many-to-many via books_custom_column_4_link
- custom_column_5 (BODEGAS): many-to-many via books_custom_column_5_link
- custom_column_6 (GRADUACION): many-to-many via books_custom_column_6_link
- Tipo de licor: viene de tags (tabla tags + books_tags_link)
"""

import os
import sqlite3
import shutil
from pathlib import Path
from typing import List, Dict, Optional, Callable


class CalibreImporter:
    def __init__(self, calibre_library_path: str, fotos_base_path: str, dest_fotos_path: str):
        self.library_path = Path(calibre_library_path)
        self.fotos_base = Path(fotos_base_path)
        self.dest_fotos = Path(dest_fotos_path)
        self.dest_fotos.mkdir(parents=True, exist_ok=True)

        self.calibre_db = self.library_path / "metadata.db"
        if not self.calibre_db.exists():
            raise FileNotFoundError(f"No se encontró metadata.db en {calibre_library_path}")

        # Mapa id -> info de columnas custom, detectado dinámicamente
        self._col_map: Dict[int, Dict] = {}
        self._load_column_map()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.calibre_db))
        conn.row_factory = sqlite3.Row
        return conn

    def _load_column_map(self):
        """Detecta las columnas custom y su tipo de acceso (directo o many-to-many)."""
        with self._get_conn() as conn:
            cols = conn.execute(
                "SELECT id, label, name, datatype FROM custom_columns ORDER BY id"
            ).fetchall()
            for c in cols:
                col_id = c['id']
                # Determinar si tiene tabla de link (many-to-many) o acceso directo
                link_table = f"books_custom_column_{col_id}_link"
                try:
                    conn.execute(f"SELECT 1 FROM {link_table} LIMIT 1")
                    has_link = True
                except Exception:
                    has_link = False

                self._col_map[col_id] = {
                    'label': c['label'],
                    'name': c['name'],
                    'datatype': c['datatype'],
                    'has_link': has_link,
                    'data_table': f"custom_column_{col_id}",
                    'link_table': link_table,
                }

    def _read_custom_value(self, conn, col_id: int, book_id: int) -> Optional[str]:
        """Lee el valor de una custom column para un libro dado."""
        info = self._col_map.get(col_id)
        if not info:
            return None
        try:
            if info['has_link']:
                row = conn.execute(f"""
                    SELECT d.value FROM {info['data_table']} d
                    JOIN {info['link_table']} l ON d.id = l.value
                    WHERE l.book = ?
                    LIMIT 1
                """, (book_id,)).fetchone()
            else:
                row = conn.execute(
                    f"SELECT value FROM {info['data_table']} WHERE book = ? LIMIT 1",
                    (book_id,)
                ).fetchone()
            return str(row['value']).strip() if row and row['value'] else None
        except Exception:
            return None

    def _find_col_by_name(self, name_lower: str) -> Optional[int]:
        """Busca una columna por nombre (insensible a mayúsculas)."""
        for col_id, info in self._col_map.items():
            if info['name'].lower() == name_lower.lower():
                return col_id
        return None

    def leer_libros(self, limite: Optional[int] = None) -> List[Dict]:
        """Lee libros de Calibre y los convierte a dicts de botella."""
        with self._get_conn() as conn:
            sql = "SELECT id, title, path FROM books ORDER BY title"
            if limite:
                sql += f" LIMIT {limite}"
            libros = conn.execute(sql).fetchall()

            # Detectar IDs de columnas por nombre
            col_bodega     = self._find_col_by_name('BODEGA')
            col_bodegas    = self._find_col_by_name('BODEGAS')
            col_caract     = self._find_col_by_name('caracterís')
            col_pais       = self._find_col_by_name('pais')
            col_botella    = self._find_col_by_name('botella tipo')
            col_graduacion = self._find_col_by_name('GRADUACION')

            resultado = []
            for libro in libros:
                bid = libro['id']

                # Destilería: primero BODEGAS, si no BODEGA
                destileria = None
                if col_bodegas:
                    destileria = self._read_custom_value(conn, col_bodegas, bid)
                if not destileria and col_bodega:
                    destileria = self._read_custom_value(conn, col_bodega, bid)

                # Graduación: quitar el % si viene como "45%"
                grad_raw = self._read_custom_value(conn, col_graduacion, bid) if col_graduacion else None
                graduacion = None
                if grad_raw:
                    try:
                        graduacion = float(grad_raw.replace('%', '').replace(',', '.').strip())
                    except ValueError:
                        graduacion = None

                # Tipo de licor desde tags
                tags = conn.execute("""
                    SELECT t.name FROM tags t
                    JOIN books_tags_link btl ON t.id = btl.tag
                    WHERE btl.book = ?
                """, (bid,)).fetchall()
                tipo_licor = tags[0]['name'] if tags else None

                botella = {
                    'marca':        libro['title'],
                    '_calibre_id':  bid,
                    '_calibre_path':libro['path'],
                    'destileria':   destileria,
                    'pais':         self._read_custom_value(conn, col_pais, bid) if col_pais else None,
                    'tipo_licor':   tipo_licor,
                    'tipo_envase':  self._read_custom_value(conn, col_botella, bid) if col_botella else None,
                    'graduacion':   graduacion,
                    'descripcion':  self._read_custom_value(conn, col_caract, bid) if col_caract else None,
                }
                resultado.append(botella)

        return resultado

    def buscar_foto(self, marca: str, calibre_path: str) -> Optional[str]:
        """
        Busca la foto con esta prioridad:
        1. Carpeta por marca en fotos_base + JPG con nombre de marca
        2. Cualquier JPG en esa subcarpeta
        3. cover.jpg en la carpeta del libro dentro de Calibre
        """
        marca_norm = marca.lower().strip()

        if self.fotos_base.exists():
            for subdir in self.fotos_base.iterdir():
                if subdir.is_dir() and subdir.name.lower().strip() == marca_norm:
                    # Buscar JPG con nombre igual al de la carpeta
                    for ext in ['.jpg', '.jpeg', '.png', '.JPG', '.JPEG', '.PNG']:
                        candidato = subdir / f"{subdir.name}{ext}"
                        if candidato.exists():
                            return str(candidato)
                    # Cualquier imagen en la carpeta
                    for f in sorted(subdir.iterdir()):
                        if f.suffix.lower() in ['.jpg', '.jpeg', '.png']:
                            return str(f)

        # Portada de Calibre
        if calibre_path:
            calibre_libro_path = self.library_path / calibre_path
            for nombre in ['cover.jpg', 'cover.jpeg', 'cover.png']:
                portada = calibre_libro_path / nombre
                if portada.exists():
                    return str(portada)

        return None

    def copiar_foto(self, foto_origen: str, marca: str) -> str:
        ext = Path(foto_origen).suffix.lower() or '.jpg'
        marca_safe = ''.join(c if c.isalnum() or c in '-_' else '_' for c in marca)
        nombre_dest = f"{marca_safe}{ext}"
        dest = self.dest_fotos / nombre_dest
        if not dest.exists():
            shutil.copy2(foto_origen, dest)
        return str(dest)

    def importar(
        self,
        db,
        limite: Optional[int] = None,
        progreso_cb: Optional[Callable[[int, int, str], None]] = None,
    ) -> Dict:
        libros = self.leer_libros(limite=limite)
        total = len(libros)
        stats = {'importados': 0, 'actualizados': 0, 'sin_foto': 0, 'errores': 0}

        for i, libro in enumerate(libros):
            if progreso_cb:
                progreso_cb(i + 1, total, libro.get('marca', ''))
            try:
                existentes = db.listar_botellas({'marca': libro['marca']})
                existe = next((b for b in existentes if b['marca'] == libro['marca']), None)

                foto_src = self.buscar_foto(libro['marca'], libro.get('_calibre_path', ''))
                if foto_src:
                    libro['foto_path'] = self.copiar_foto(foto_src, libro['marca'])
                else:
                    stats['sin_foto'] += 1

                # Limpiar campos internos
                for k in ['_calibre_id', '_calibre_path']:
                    libro.pop(k, None)

                if existe:
                    db.actualizar_botella(existe['id'], libro)
                    stats['actualizados'] += 1
                else:
                    db.insertar_botella(libro)
                    stats['importados'] += 1
            except Exception as e:
                stats['errores'] += 1
                print(f"Error importando {libro.get('marca', '?')}: {e}")

        return stats

    def detectar_novedades(self, db) -> List[str]:
        libros = self.leer_libros()
        marcas_calibre = {l['marca'] for l in libros}
        marcas_local = set(db.valores_unicos('marca'))
        return sorted(marcas_calibre - marcas_local)

    def obtener_custom_columns_disponibles(self) -> List[str]:
        return [f"{info['name']} (col_{col_id})" for col_id, info in self._col_map.items()]
