import sqlite3
from contextlib import contextmanager
from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('administrador', 'operador')),
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS tipos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS tallas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    orden INTEGER NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS presentaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    tara_g INTEGER NOT NULL CHECK (tara_g >= 0),
    peso_min_g INTEGER NOT NULL DEFAULT 0 CHECK (peso_min_g >= 0),
    peso_max_g INTEGER NOT NULL DEFAULT 0 CHECK (peso_max_g >= 0),
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_id INTEGER NOT NULL REFERENCES tipos(id),
    talla_id INTEGER NOT NULL REFERENCES tallas(id),
    estado TEXT NOT NULL CHECK (estado IN ('crudo', 'cocido', 'limpio')),
    precio_kg_c INTEGER NOT NULL CHECK (precio_kg_c >= 0),
    stock_minimo_g INTEGER NOT NULL DEFAULT 5000 CHECK (stock_minimo_g >= 0),
    activo INTEGER NOT NULL DEFAULT 1,
    UNIQUE (tipo_id, talla_id, estado)
);

CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    tipo_mov TEXT NOT NULL CHECK (tipo_mov IN ('entrada', 'despique_salida', 'despique_entrada', 'venta', 'ajuste')),
    delta_g INTEGER NOT NULL,
    presentacion_id INTEGER REFERENCES presentaciones(id),
    cantidad_envases INTEGER NOT NULL DEFAULT 1 CHECK (cantidad_envases >= 1),
    referencia_id INTEGER,
    nota TEXT NOT NULL DEFAULT '',
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS despiques (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_crudo_id INTEGER NOT NULL REFERENCES productos(id),
    producto_limpio_id INTEGER REFERENCES productos(id),
    producto_cocido_id INTEGER REFERENCES productos(id),
    entrada_g INTEGER NOT NULL CHECK (entrada_g > 0),
    limpio_g INTEGER NOT NULL DEFAULT 0 CHECK (limpio_g >= 0),
    cocido_g INTEGER NOT NULL DEFAULT 0 CHECK (cocido_g >= 0),
    salida_g INTEGER NOT NULL CHECK (salida_g > 0),
    merma_g INTEGER NOT NULL CHECK (merma_g >= 0),
    nota TEXT NOT NULL DEFAULT '',
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    telefono TEXT NOT NULL DEFAULT '',
    rfc TEXT NOT NULL DEFAULT '',
    notas TEXT NOT NULL DEFAULT '',
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS ventas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    tipo_pago TEXT NOT NULL CHECK (tipo_pago IN ('contado', 'fiado')),
    cliente_id INTEGER REFERENCES clientes(id),
    factura_nombre TEXT NOT NULL DEFAULT '',
    factura_rfc TEXT NOT NULL DEFAULT '',
    total_c INTEGER NOT NULL CHECK (total_c >= 0),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS venta_detalle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    presentacion_id INTEGER NOT NULL REFERENCES presentaciones(id),
    cantidad_envases INTEGER NOT NULL DEFAULT 1 CHECK (cantidad_envases >= 1),
    bruto_g INTEGER NOT NULL CHECK (bruto_g > 0),
    tara_g INTEGER NOT NULL CHECK (tara_g >= 0),
    neto_g INTEGER NOT NULL CHECK (neto_g > 0),
    precio_kg_c INTEGER NOT NULL CHECK (precio_kg_c >= 0),
    importe_c INTEGER NOT NULL CHECK (importe_c >= 0)
);

CREATE TABLE IF NOT EXISTS abonos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id INTEGER NOT NULL REFERENCES ventas(id),
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    monto_c INTEGER NOT NULL CHECK (monto_c > 0),
    nota TEXT NOT NULL DEFAULT '',
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos(producto_id);
CREATE INDEX IF NOT EXISTS idx_ventas_creado ON ventas(creado_en);
CREATE INDEX IF NOT EXISTS idx_despiques_creado ON despiques(creado_en);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaccion_inmediata(conn: sqlite3.Connection | None = None):
    db = conn or get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def _columnas_tabla(db: sqlite3.Connection, tabla: str) -> dict[str, sqlite3.Row]:
    return {r["name"]: r for r in db.execute(f"PRAGMA table_info({tabla})").fetchall()}


def migrar_bd(db: sqlite3.Connection) -> None:
    # 1. Presentaciones: agregar peso_min_g y peso_max_g si faltan
    cols_pres = _columnas_tabla(db, "presentaciones")
    agrego_peso_normal = False
    if "peso_min_g" not in cols_pres:
        db.execute("ALTER TABLE presentaciones ADD COLUMN peso_min_g INTEGER NOT NULL DEFAULT 0")
        agrego_peso_normal = True
    if "peso_max_g" not in cols_pres:
        db.execute("ALTER TABLE presentaciones ADD COLUMN peso_max_g INTEGER NOT NULL DEFAULT 0")
        agrego_peso_normal = True
    if agrego_peso_normal:
        db.execute(
            "UPDATE presentaciones SET peso_min_g = 20000, peso_max_g = 20000 WHERE nombre = 'Caja' AND peso_min_g = 0 AND peso_max_g = 0"
        )
        db.execute(
            "UPDATE presentaciones SET peso_min_g = 45000, peso_max_g = 50000 WHERE nombre = 'Costal' AND peso_min_g = 0 AND peso_max_g = 0"
        )

    # 2. Productos: asegurar CHECK con estado 'cocido' y stock_minimo_g
    cols_prod = _columnas_tabla(db, "productos")
    if "stock_minimo_g" not in cols_prod:
        db.execute("ALTER TABLE productos ADD COLUMN stock_minimo_g INTEGER NOT NULL DEFAULT 5000")
    sql_prod = db.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'productos'"
    ).fetchone()
    if sql_prod and "'cocido'" not in (sql_prod["sql"] or ""):
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute(
                """
                CREATE TABLE productos_mig (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tipo_id INTEGER NOT NULL REFERENCES tipos(id),
                    talla_id INTEGER NOT NULL REFERENCES tallas(id),
                    estado TEXT NOT NULL CHECK (estado IN ('crudo', 'cocido', 'limpio')),
                    precio_kg_c INTEGER NOT NULL CHECK (precio_kg_c >= 0),
                    stock_minimo_g INTEGER NOT NULL DEFAULT 5000 CHECK (stock_minimo_g >= 0),
                    activo INTEGER NOT NULL DEFAULT 1,
                    UNIQUE (tipo_id, talla_id, estado)
                )
                """
            )
            db.execute(
                """
                INSERT INTO productos_mig (id, tipo_id, talla_id, estado, precio_kg_c, stock_minimo_g, activo)
                SELECT id, tipo_id, talla_id, estado, precio_kg_c, stock_minimo_g, activo FROM productos
                """
            )
            db.execute("DROP TABLE productos")
            db.execute("ALTER TABLE productos_mig RENAME TO productos")
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.execute("PRAGMA foreign_keys = ON")

    # 3. Despiques: columnas nuevas y producto_limpio_id opcional
    cols_desp = _columnas_tabla(db, "despiques")
    limpio_notnull = cols_desp.get("producto_limpio_id") and cols_desp["producto_limpio_id"]["notnull"] == 1
    if limpio_notnull:
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute(
                """
                CREATE TABLE despiques_mig (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    producto_crudo_id INTEGER NOT NULL REFERENCES productos(id),
                    producto_limpio_id INTEGER REFERENCES productos(id),
                    producto_cocido_id INTEGER REFERENCES productos(id),
                    entrada_g INTEGER NOT NULL CHECK (entrada_g > 0),
                    limpio_g INTEGER NOT NULL DEFAULT 0 CHECK (limpio_g >= 0),
                    cocido_g INTEGER NOT NULL DEFAULT 0 CHECK (cocido_g >= 0),
                    salida_g INTEGER NOT NULL CHECK (salida_g > 0),
                    merma_g INTEGER NOT NULL CHECK (merma_g >= 0),
                    nota TEXT NOT NULL DEFAULT '',
                    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
                    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                )
                """
            )
            sel_limpio_g = "limpio_g" if "limpio_g" in cols_desp else "salida_g"
            sel_cocido_g = "cocido_g" if "cocido_g" in cols_desp else "0"
            sel_cocido_id = "producto_cocido_id" if "producto_cocido_id" in cols_desp else "NULL"
            db.execute(
                f"""
                INSERT INTO despiques_mig (
                    id, producto_crudo_id, producto_limpio_id, producto_cocido_id,
                    entrada_g, limpio_g, cocido_g, salida_g, merma_g, nota, usuario_id, creado_en
                )
                SELECT
                    id, producto_crudo_id, producto_limpio_id, {sel_cocido_id},
                    entrada_g, {sel_limpio_g}, {sel_cocido_g}, salida_g, merma_g, nota, usuario_id, creado_en
                FROM despiques
                """
            )
            db.execute("DROP TABLE despiques")
            db.execute("ALTER TABLE despiques_mig RENAME TO despiques")
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.execute("PRAGMA foreign_keys = ON")
    else:
        if "producto_cocido_id" not in cols_desp:
            db.execute("ALTER TABLE despiques ADD COLUMN producto_cocido_id INTEGER REFERENCES productos(id)")
        if "limpio_g" not in cols_desp:
            db.execute("ALTER TABLE despiques ADD COLUMN limpio_g INTEGER NOT NULL DEFAULT 0")
            db.execute("UPDATE despiques SET limpio_g = salida_g WHERE limpio_g = 0 AND cocido_g = 0")
        if "cocido_g" not in cols_desp:
            db.execute("ALTER TABLE despiques ADD COLUMN cocido_g INTEGER NOT NULL DEFAULT 0")

    # 4. Clientes: rfc
    cols_cli = _columnas_tabla(db, "clientes")
    if "rfc" not in cols_cli:
        db.execute("ALTER TABLE clientes ADD COLUMN rfc TEXT NOT NULL DEFAULT ''")

    # 5. Ventas: folio, factura_nombre, factura_rfc
    cols_ven = _columnas_tabla(db, "ventas")
    if "folio" not in cols_ven:
        db.execute("ALTER TABLE ventas ADD COLUMN folio TEXT NOT NULL DEFAULT ''")
        db.execute("UPDATE ventas SET folio = printf('V-%05d', id) WHERE folio = ''")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_ventas_folio ON ventas(folio)")
    if "factura_nombre" not in cols_ven:
        db.execute("ALTER TABLE ventas ADD COLUMN factura_nombre TEXT NOT NULL DEFAULT ''")
    if "factura_rfc" not in cols_ven:
        db.execute("ALTER TABLE ventas ADD COLUMN factura_rfc TEXT NOT NULL DEFAULT ''")

    # 6. Movimientos y venta_detalle: presentacion_id y cantidad_envases
    cols_mov = _columnas_tabla(db, "movimientos")
    if "presentacion_id" not in cols_mov:
        db.execute("ALTER TABLE movimientos ADD COLUMN presentacion_id INTEGER REFERENCES presentaciones(id)")
    if "cantidad_envases" not in cols_mov:
        db.execute("ALTER TABLE movimientos ADD COLUMN cantidad_envases INTEGER NOT NULL DEFAULT 1")

    cols_vd = _columnas_tabla(db, "venta_detalle")
    if "cantidad_envases" not in cols_vd:
        db.execute("ALTER TABLE venta_detalle ADD COLUMN cantidad_envases INTEGER NOT NULL DEFAULT 1")


def init_db(conn: sqlite3.Connection | None = None) -> None:
    db = conn or get_db()
    db.executescript(SCHEMA_SQL)
    migrar_bd(db)


def seed_db(conn: sqlite3.Connection | None = None) -> None:
    db = conn or get_db()
    usuarios_base = [
        ("admin", "Administrador General", "admin123", "administrador"),
        ("operador1", "Operador Turno 1", "operador123", "operador"),
        ("operador2", "Operador Turno 2", "operador123", "operador"),
    ]
    for username, nombre, pwd, rol in usuarios_base:
        db.execute(
            """
            INSERT OR IGNORE INTO usuarios (username, nombre, password_hash, rol)
            VALUES (?, ?, ?, ?)
            """,
            (username, nombre, generate_password_hash(pwd), rol),
        )

    tipos = [
        "Camarón de laguna con cabeza",
        "Camarón chico de laguna con cabeza",
        "Camarón de mar sin cabeza",
        "Camarón de mar con cabeza",
        "Camarón grande de mar con cabeza",
        "Camarón piojo sin cabeza",
    ]
    for nombre in tipos:
        db.execute("INSERT OR IGNORE INTO tipos (nombre) VALUES (?)", (nombre,))

    tallas = [("Chico", 1), ("Mediano", 2), ("Grande", 3)]
    for nombre, orden in tallas:
        db.execute(
            "INSERT OR IGNORE INTO tallas (nombre, orden) VALUES (?, ?)",
            (nombre, orden),
        )

    presentaciones = [
        ("Caja", 1200, 20000, 20000),
        ("Costal", 500, 45000, 50000),
        ("Sin envase", 0, 0, 0),
    ]
    for nombre, tara_g, peso_min_g, peso_max_g in presentaciones:
        db.execute(
            """
            INSERT OR IGNORE INTO presentaciones (nombre, tara_g, peso_min_g, peso_max_g)
            VALUES (?, ?, ?, ?)
            """,
            (nombre, tara_g, peso_min_g, peso_max_g),
        )

    count_prod = db.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    if count_prod == 0:
        precios_crudo = {"Chico": 9550, "Mediano": 12000, "Grande": 15000}
        precios_cocido = {"Chico": 13500, "Mediano": 16500, "Grande": 20500}
        precios_limpio = {"Chico": 15500, "Mediano": 19000, "Grande": 24000}
        tipo_rows = db.execute("SELECT id FROM tipos ORDER BY id").fetchall()
        talla_rows = db.execute("SELECT id, nombre FROM tallas ORDER BY orden").fetchall()
        for t in tipo_rows:
            for ta in talla_rows:
                for estado, precios in (
                    ("crudo", precios_crudo),
                    ("cocido", precios_cocido),
                    ("limpio", precios_limpio),
                ):
                    db.execute(
                        """
                        INSERT OR IGNORE INTO productos (tipo_id, talla_id, estado, precio_kg_c, stock_minimo_g)
                        VALUES (?, ?, ?, ?, 5000)
                        """,
                        (t["id"], ta["id"], estado, precios[ta["nombre"]]),
                    )
