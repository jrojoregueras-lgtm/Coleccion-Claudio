"""
Módulo central de base de datos — Botellitas
Gestiona el esquema SQLite compartido entre Windows y Android.
"""

import sqlite3
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple


DB_VERSION = 2

CREATE_TABLES_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS meta (
    clave   TEXT PRIMARY KEY,
    valor   TEXT
);

CREATE TABLE IF NOT EXISTS botellas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid          TEXT UNIQUE NOT NULL,
    marca         TEXT NOT NULL,
    destileria    TEXT,
    pais          TEXT,
    tipo_licor    TEXT,
    tipo_envase   TEXT,
    graduacion    REAL,
    descripcion   TEXT,
    foto_path     TEXT,
    precio        REAL,
    fecha_compra  TEXT,
    notas         TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    deleted       INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sync_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    operacion   TEXT NOT NULL,
    botella_uuid TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    synced      INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_botellas_marca       ON botellas(marca);
CREATE INDEX IF NOT EXISTS idx_botellas_pais        ON botellas(pais);
CREATE INDEX IF NOT EXISTS idx_botellas_tipo_licor  ON botellas(tipo_licor);
CREATE INDEX IF NOT EXISTS idx_botellas_updated_at  ON botellas(updated_at);
CREATE INDEX IF NOT EXISTS idx_botellas_deleted     ON botellas(deleted);
CREATE INDEX IF NOT EXISTS idx_sync_synced          ON sync_log(synced);
"""

CAMPOS_UNICOS = ["marca", "destileria", "pais", "tipo_licor", "tipo_envase"]


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.device_id = None
        os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript(CREATE_TABLES_SQL)
            # Guardar device_id único por instalación
            row = conn.execute("SELECT valor FROM meta WHERE clave='device_id'").fetchone()
            if row:
                self.device_id = row["valor"]
            else:
                self.device_id = str(uuid.uuid4())
                conn.execute("INSERT INTO meta VALUES ('device_id', ?)", (self.device_id,))
            # Versión de esquema
            conn.execute(
                "INSERT OR REPLACE INTO meta VALUES ('db_version', ?)",
                (str(DB_VERSION),)
            )

    # ─────────────────────────────────────────────
    # CRUD BOTELLAS
    # ─────────────────────────────────────────────

    def insertar_botella(self, datos: Dict[str, Any]) -> int:
        """Inserta una botella nueva. Devuelve el id."""
        ahora = now_iso()
        botella_uuid = datos.get("uuid") or str(uuid.uuid4())
        with self._get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO botellas
                    (uuid, marca, destileria, pais, tipo_licor, tipo_envase,
                     graduacion, descripcion, foto_path, precio, fecha_compra,
                     notas, created_at, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                botella_uuid,
                datos.get("marca", ""),
                datos.get("destileria"),
                datos.get("pais"),
                datos.get("tipo_licor"),
                datos.get("tipo_envase"),
                datos.get("graduacion"),
                datos.get("descripcion"),
                datos.get("foto_path"),
                datos.get("precio"),
                datos.get("fecha_compra"),
                datos.get("notas"),
                datos.get("created_at", ahora),
                ahora,
            ))
            bid = cur.lastrowid
            self._log_sync(conn, "INSERT", botella_uuid)
            return bid

    def actualizar_botella(self, botella_id: int, datos: Dict[str, Any]) -> bool:
        """Actualiza campos de una botella existente."""
        ahora = now_iso()
        campos = [
            "marca", "destileria", "pais", "tipo_licor", "tipo_envase",
            "graduacion", "descripcion", "foto_path", "precio",
            "fecha_compra", "notas"
        ]
        sets = ", ".join(f"{c}=?" for c in campos if c in datos)
        vals = [datos[c] for c in campos if c in datos]
        if not sets:
            return False
        vals += [ahora, botella_id]
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE botellas SET {sets}, updated_at=? WHERE id=? AND deleted=0",
                vals
            )
            row = conn.execute("SELECT uuid FROM botellas WHERE id=?", (botella_id,)).fetchone()
            if row:
                self._log_sync(conn, "UPDATE", row["uuid"])
        return True

    def eliminar_botella(self, botella_id: int) -> bool:
        """Soft-delete: marca como eliminada."""
        ahora = now_iso()
        with self._get_conn() as conn:
            row = conn.execute("SELECT uuid FROM botellas WHERE id=?", (botella_id,)).fetchone()
            if not row:
                return False
            conn.execute(
                "UPDATE botellas SET deleted=1, updated_at=? WHERE id=?",
                (ahora, botella_id)
            )
            self._log_sync(conn, "DELETE", row["uuid"])
        return True

    def obtener_botella(self, botella_id: int) -> Optional[Dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM botellas WHERE id=? AND deleted=0", (botella_id,)
            ).fetchone()
            return dict(row) if row else None

    def listar_botellas(
        self,
        filtros: Optional[Dict] = None,
        orden: str = "marca",
        limite: int = 0,
        offset: int = 0,
    ) -> List[Dict]:
        """
        Devuelve botellas con filtros opcionales.
        filtros: dict con keys = columna, value = valor a filtrar (LIKE).
        """
        where = ["deleted=0"]
        params = []
        if filtros:
            for col, val in filtros.items():
                if val and col in [
                    "marca", "destileria", "pais", "tipo_licor",
                    "tipo_envase", "graduacion", "precio"
                ]:
                    where.append(f"{col} LIKE ?")
                    params.append(f"%{val}%")
        sql = f"SELECT * FROM botellas WHERE {' AND '.join(where)} ORDER BY {orden}"
        if limite:
            sql += f" LIMIT {limite} OFFSET {offset}"
        with self._get_conn() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def contar_botellas(self, filtros: Optional[Dict] = None) -> int:
        where = ["deleted=0"]
        params = []
        if filtros:
            for col, val in filtros.items():
                if val:
                    where.append(f"{col} LIKE ?")
                    params.append(f"%{val}%")
        with self._get_conn() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) as n FROM botellas WHERE {' AND '.join(where)}",
                params
            ).fetchone()
            return row["n"]

    # ─────────────────────────────────────────────
    # VALORES ÚNICOS PARA DESPLEGABLES
    # ─────────────────────────────────────────────

    def valores_unicos(self, campo: str) -> List[str]:
        """Devuelve valores distintos y no nulos de un campo, ordenados."""
        if campo not in CAMPOS_UNICOS + ["pais"]:
            return []
        with self._get_conn() as conn:
            rows = conn.execute(
                f"SELECT DISTINCT {campo} FROM botellas WHERE {campo} IS NOT NULL AND deleted=0 ORDER BY {campo}"
            ).fetchall()
            return [r[0] for r in rows if r[0]]

    def buscar_duplicado(self, campo: str, valor: str) -> bool:
        """Devuelve True si ya existe ese valor en el campo."""
        if campo not in CAMPOS_UNICOS:
            return False
        with self._get_conn() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) as n FROM botellas WHERE {campo}=? AND deleted=0",
                (valor,)
            ).fetchone()
            return row["n"] > 0

    # ─────────────────────────────────────────────
    # SINCRONIZACIÓN
    # ─────────────────────────────────────────────

    def _log_sync(self, conn: sqlite3.Connection, operacion: str, botella_uuid: str):
        conn.execute(
            "INSERT INTO sync_log (operacion, botella_uuid, timestamp) VALUES (?,?,?)",
            (operacion, botella_uuid, now_iso())
        )

    def obtener_cambios_no_sincronizados(self) -> List[Dict]:
        """Devuelve botellas modificadas que aún no se sincronizaron."""
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT b.* FROM botellas b
                INNER JOIN (
                    SELECT botella_uuid, MAX(timestamp) as ts
                    FROM sync_log WHERE synced=0
                    GROUP BY botella_uuid
                ) s ON b.uuid = s.botella_uuid
            """).fetchall()
            return [dict(r) for r in rows]

    def marcar_sincronizado(self, uuids: List[str]):
        """Marca entradas del log como sincronizadas."""
        with self._get_conn() as conn:
            conn.executemany(
                "UPDATE sync_log SET synced=1 WHERE botella_uuid=?",
                [(u,) for u in uuids]
            )

    def upsert_desde_sync(self, botella: Dict) -> str:
        """
        Inserta o actualiza una botella recibida por sync.
        Resuelve conflictos: gana el updated_at más reciente.
        Devuelve 'inserted', 'updated' o 'skipped'.
        """
        with self._get_conn() as conn:
            local = conn.execute(
                "SELECT updated_at FROM botellas WHERE uuid=?", (botella["uuid"],)
            ).fetchone()
            if local is None:
                self.insertar_botella(botella)
                return "inserted"
            if botella["updated_at"] > local["updated_at"]:
                campos = [
                    "marca", "destileria", "pais", "tipo_licor", "tipo_envase",
                    "graduacion", "descripcion", "foto_path", "precio",
                    "fecha_compra", "notas", "deleted", "updated_at"
                ]
                sets = ", ".join(f"{c}=?" for c in campos)
                vals = [botella.get(c) for c in campos] + [botella["uuid"]]
                conn.execute(f"UPDATE botellas SET {sets} WHERE uuid=?", vals)
                return "updated"
            return "skipped"

    def exportar_todo(self) -> List[Dict]:
        """Exporta todas las botellas (incluyendo eliminadas) para sync."""
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM botellas").fetchall()
            return [dict(r) for r in rows]

    # ─────────────────────────────────────────────
    # BACKUP
    # ─────────────────────────────────────────────

    def backup(self, destino_path: str):
        """Copia la base de datos a destino_path."""
        import shutil
        shutil.copy2(self.db_path, destino_path)

    def restaurar(self, origen_path: str):
        """Reemplaza la BD actual con el backup."""
        import shutil
        # Verificar integridad del origen
        try:
            test = sqlite3.connect(origen_path)
            test.execute("PRAGMA integrity_check").fetchone()
            test.close()
        except Exception as e:
            raise ValueError(f"El archivo de backup no es válido: {e}")
        shutil.copy2(origen_path, self.db_path)
