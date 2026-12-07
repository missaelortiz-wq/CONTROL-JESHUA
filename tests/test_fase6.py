import json
import sqlite3
from app import create_app
from app.db import get_db
from tests.conftest import extraer_csrf, iniciar_sesion


def test_tres_estados_y_presentaciones_peso_normal(app, client):
    resp = iniciar_sesion(client, "admin", "admin123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        estados = {r["estado"] for r in db.execute("SELECT DISTINCT estado FROM productos").fetchall()}
        assert estados == {"crudo", "cocido", "limpio"}
        assert db.execute("SELECT COUNT(*) FROM productos").fetchone()[0] == 6 * 3 * 3

        costal = db.execute("SELECT id, peso_min_g, peso_max_g FROM presentaciones WHERE nombre = 'Costal'").fetchone()
        caja = db.execute("SELECT id, peso_min_g, peso_max_g FROM presentaciones WHERE nombre = 'Caja'").fetchone()
        assert (costal["peso_min_g"], costal["peso_max_g"]) == (45000, 50000)
        assert (caja["peso_min_g"], caja["peso_max_g"]) == (20000, 20000)

        prod_crudo = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]

    # Entrada fuera de peso normal en costal (10.5 - 0.5 = 10 kg < 45 kg): avisa en amarillo pero deja guardar
    r_aviso = client.post(
        "/entradas",
        data={
            "producto_id": prod_crudo,
            "presentacion_id": costal["id"],
            "bruto_kg": "10.5",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html_aviso = r_aviso.data.decode("utf-8")
    assert "peso fuera de lo normal" in html_aviso.lower()
    assert "10.00 kg" in html_aviso

    # Editar peso normal de Caja en catálogo
    client.post(
        f"/catalogo/presentaciones/{caja['id']}/tara",
        data={"tara_kg": "1.200", "peso_min_kg": "18", "peso_max_kg": "22", "csrf_token": token},
        follow_redirects=True,
    )
    with app.app_context():
        db = get_db()
        caja_act = db.execute("SELECT peso_min_g, peso_max_g FROM presentaciones WHERE id = ?", (caja["id"],)).fetchone()
        assert (caja_act["peso_min_g"], caja_act["peso_max_g"]) == (18000, 22000)


def test_entrada_100000kg_y_validacion_decimales(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        prod_crudo = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    # Más de 3 decimales se rechaza
    r_dec = client.post(
        "/entradas",
        data={"producto_id": prod_crudo, "presentacion_id": sin_envase, "bruto_kg": "10.1234", "csrf_token": token},
        follow_redirects=True,
    )
    assert "máximo 3 decimales" in r_dec.data.decode("utf-8").lower()

    # Entrada sin tope: 100000 kg se acepta
    r_big = client.post(
        "/entradas",
        data={"producto_id": prod_crudo, "presentacion_id": sin_envase, "bruto_kg": "100000", "csrf_token": token},
        follow_redirects=True,
    )
    assert "100,000.00 kg" in r_big.data.decode("utf-8")


def test_despique_doble_salida_rechaza_suma_mayor(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        crudo = db.execute("SELECT id, tipo_id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()
        limpio = db.execute("SELECT id FROM productos WHERE tipo_id = ? AND estado = 'limpio' LIMIT 1", (crudo["tipo_id"],)).fetchone()
        cocido = db.execute("SELECT id FROM productos WHERE tipo_id = ? AND estado = 'cocido' LIMIT 1", (crudo["tipo_id"],)).fetchone()
        sin_envase = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    client.post(
        "/entradas",
        data={"producto_id": crudo["id"], "presentacion_id": sin_envase, "bruto_kg": "30", "csrf_token": token},
        follow_redirects=True,
    )

    # Suma de limpio + cocido (6 + 5 = 11) > entrada (10) se rechaza
    r_bad = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "producto_cocido_id": cocido["id"],
            "entrada_kg": "10",
            "limpio_kg": "6",
            "cocido_kg": "5",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "salida no puede ser mayor" in r_bad.data.decode("utf-8").lower()

    # 10 kg crudo -> 4 kg limpio + 2.5 kg cocido = merma 3.5 kg y rendimiento 65.00 %
    r_ok = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "producto_cocido_id": cocido["id"],
            "entrada_kg": "10",
            "limpio_kg": "4",
            "cocido_kg": "2.5",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html = r_ok.data.decode("utf-8")
    assert "4.00" in html
    assert "2.50" in html
    assert "3.50 kg" in html
    assert "65.00 %" in html


def test_folios_consecutivos_y_factura_interna(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        prod_id = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    client.post(
        "/entradas",
        data={"producto_id": prod_id, "presentacion_id": sin_envase, "bruto_kg": "100", "csrf_token": token},
        follow_redirects=True,
    )

    for _ in range(2):
        client.post(
            "/ventas/nueva",
            data={
                "items_json": json.dumps([{"producto_id": prod_id, "presentacion_id": sin_envase, "bruto_kg": "5", "tara_kg": "0"}]),
                "tipo_pago": "contado",
                "csrf_token": token,
            },
            follow_redirects=True,
        )

    with app.app_context():
        db = get_db()
        folios = [r["folio"] for r in db.execute("SELECT folio FROM ventas ORDER BY id").fetchall()]
        assert folios == ["V-00001", "V-00002"]

    # Actualizar datos opcionales de factura y verificar leyenda sin validez fiscal
    r_fac = client.post(
        "/ventas/1/factura",
        data={"factura_nombre": "Mariscos Sinaloa SA", "factura_rfc": "MSI200101AB1", "csrf_token": token},
        follow_redirects=True,
    )
    fac_html = r_fac.data.decode("utf-8")
    assert "V-00001" in fac_html
    assert "Despicadero Jeshua" in fac_html
    assert "Mariscos Sinaloa SA" in fac_html
    assert "MSI200101AB1" in fac_html
    assert "Comprobante interno, sin validez fiscal" in fac_html


def test_migracion_automatica_bd_existente(tmp_path):
    db_path = tmp_path / "antigua.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            nombre TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('administrador', 'operador')),
            activo INTEGER NOT NULL DEFAULT 1,
            creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        CREATE TABLE tipos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE tallas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            orden INTEGER NOT NULL DEFAULT 0,
            activo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE presentaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            tara_g INTEGER NOT NULL CHECK (tara_g >= 0),
            activo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo_id INTEGER NOT NULL REFERENCES tipos(id),
            talla_id INTEGER NOT NULL REFERENCES tallas(id),
            estado TEXT NOT NULL CHECK (estado IN ('crudo', 'limpio')),
            precio_kg_c INTEGER NOT NULL CHECK (precio_kg_c >= 0),
            activo INTEGER NOT NULL DEFAULT 1,
            UNIQUE (tipo_id, talla_id, estado)
        );
        CREATE TABLE despiques (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_crudo_id INTEGER NOT NULL REFERENCES productos(id),
            producto_limpio_id INTEGER NOT NULL REFERENCES productos(id),
            entrada_g INTEGER NOT NULL CHECK (entrada_g > 0),
            salida_g INTEGER NOT NULL CHECK (salida_g > 0),
            merma_g INTEGER NOT NULL CHECK (merma_g >= 0),
            nota TEXT NOT NULL DEFAULT '',
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        CREATE TABLE clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            telefono TEXT NOT NULL DEFAULT '',
            notas TEXT NOT NULL DEFAULT '',
            activo INTEGER NOT NULL DEFAULT 1,
            creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        CREATE TABLE ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo_pago TEXT NOT NULL CHECK (tipo_pago IN ('contado', 'fiado')),
            cliente_id INTEGER REFERENCES clientes(id),
            total_c INTEGER NOT NULL CHECK (total_c >= 0),
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        INSERT INTO usuarios (username, nombre, password_hash, rol) VALUES ('admin', 'Admin Viejo', 'hash', 'administrador');
        INSERT INTO tipos (nombre) VALUES ('Blanco histórico');
        INSERT INTO tallas (nombre, orden) VALUES ('Chico', 1);
        INSERT INTO presentaciones (nombre, tara_g) VALUES ('Caja', 1200), ('Costal', 500);
        INSERT INTO productos (tipo_id, talla_id, estado, precio_kg_c) VALUES (1, 1, 'crudo', 10000), (1, 1, 'limpio', 18000);
        INSERT INTO clientes (nombre, telefono) VALUES ('Cliente Antiguo', '6670000000');
        INSERT INTO ventas (tipo_pago, cliente_id, total_c, usuario_id) VALUES ('contado', 1, 25000, 1);
        INSERT INTO despiques (producto_crudo_id, producto_limpio_id, entrada_g, salida_g, merma_g, usuario_id) VALUES (1, 2, 10000, 6500, 3500, 1);
        """
    )
    conn.commit()
    conn.close()

    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(db_path)})
    with app.app_context():
        db = get_db()
        # Datos existentes preservados
        assert db.execute("SELECT nombre FROM tipos WHERE id = 1").fetchone()["nombre"] == "Blanco histórico"
        assert db.execute("SELECT folio, total_c FROM ventas WHERE id = 1").fetchone()["folio"] == "V-00001"

        # Columnas nuevas en presentaciones con valores por defecto migrados
        caja = db.execute("SELECT peso_min_g, peso_max_g FROM presentaciones WHERE nombre = 'Caja'").fetchone()
        costal = db.execute("SELECT peso_min_g, peso_max_g FROM presentaciones WHERE nombre = 'Costal'").fetchone()
        assert (caja["peso_min_g"], caja["peso_max_g"]) == (20000, 20000)
        assert (costal["peso_min_g"], costal["peso_max_g"]) == (45000, 50000)

        # Estado cocido permitido ahora en productos
        db.execute("INSERT INTO productos (tipo_id, talla_id, estado, precio_kg_c) VALUES (1, 1, 'cocido', 15000)")
        cocido_id = db.execute("SELECT id FROM productos WHERE estado = 'cocido'").fetchone()["id"]

        # Despique antiguo preservado y nuevo despique solo cocido (producto_limpio_id NULL) permitido
        desp_antiguo = db.execute("SELECT limpio_g, cocido_g FROM despiques WHERE id = 1").fetchone()
        assert (desp_antiguo["limpio_g"], desp_antiguo["cocido_g"]) == (6500, 0)
        db.execute(
            """
            INSERT INTO despiques (producto_crudo_id, producto_limpio_id, producto_cocido_id, entrada_g, limpio_g, cocido_g, salida_g, merma_g, usuario_id)
            VALUES (1, NULL, ?, 5000, 0, 3500, 3500, 1500, 1)
            """,
            (cocido_id,),
        )

        # Columnas nuevas en clientes y ventas
        cols_cli = {r["name"] for r in db.execute("PRAGMA table_info(clientes)").fetchall()}
        cols_ven = {r["name"] for r in db.execute("PRAGMA table_info(ventas)").fetchall()}
        assert "rfc" in cols_cli
        assert {"folio", "factura_nombre", "factura_rfc"}.issubset(cols_ven)
