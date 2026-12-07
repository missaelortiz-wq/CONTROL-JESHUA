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


def init_db(conn: sqlite3.Connection | None = None) -> None:
    db = conn or get_db()
    db.executescript(SCHEMA_SQL)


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
