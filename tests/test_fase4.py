import json
from datetime import date
from app.db import get_db
from app.services import calcular_importe_centavos
from tests.conftest import extraer_csrf, iniciar_sesion


def test_calculo_importe_centavos():
    assert calcular_importe_centavos(23800, 12000) == 285600  # 23.8 kg * $120 = $2,856.00
    assert calcular_importe_centavos(10000, 9550) == 95500    # 10.0 kg * $95.50 = $955.00


def test_venta_contado_existencia_rechazos_y_precio_historico(app, client):
    resp_admin = iniciar_sesion(client, "admin", "admin123")
    token = extraer_csrf(resp_admin.data)

    with app.app_context():
        db = get_db()
        # Producto Mediano ($120.00) y Chico ($95.50)
        prod_120 = db.execute(
            """
            SELECT p.id FROM productos p
            JOIN tipos t ON t.id = p.tipo_id
            JOIN tallas ta ON ta.id = p.talla_id
            WHERE t.nombre = 'Camarón de laguna con cabeza' AND ta.nombre = 'Mediano' AND p.estado = 'crudo'
            """
        ).fetchone()["id"]
        prod_95 = db.execute(
            """
            SELECT p.id FROM productos p
            JOIN tipos t ON t.id = p.tipo_id
            JOIN tallas ta ON ta.id = p.talla_id
            WHERE t.nombre = 'Camarón de laguna con cabeza' AND ta.nombre = 'Chico' AND p.estado = 'crudo'
            """
        ).fetchone()["id"]
        caja_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Caja'").fetchone()["id"]
        costal_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Costal'").fetchone()["id"]
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    # Cargar 100 kg en prod_120 y 50 kg en prod_95
    client.post(
        "/entradas",
        data={"producto_id": prod_120, "presentacion_id": sin_envase_id, "bruto_kg": "100", "csrf_token": token},
        follow_redirects=True,
    )
    client.post(
        "/entradas",
        data={"producto_id": prod_95, "presentacion_id": sin_envase_id, "bruto_kg": "50", "csrf_token": token},
        follow_redirects=True,
    )

    # Tara >= bruto se rechaza
    r_tara = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_120, "presentacion_id": caja_id, "bruto_kg": "1.2", "tara_kg": "1.2"}]),
            "tipo_pago": "contado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "tara debe ser menor" in r_tara.data.decode("utf-8").lower()

    # Venta 1: bruto 25.0 - tara 1.2 = 23.8 kg x $120 = $2,856.00 (deja 76.2 kg)
    r_v1 = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_120, "presentacion_id": caja_id, "bruto_kg": "25.0", "tara_kg": "1.2"}]),
            "tipo_pago": "contado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html_v1 = r_v1.data.decode("utf-8")
    assert "$2,856.00" in html_v1
    assert "23.80" in html_v1
    assert "Despicadero Jeshua" in html_v1

    with app.app_context():
        db = get_db()
        ex_120 = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (prod_120,),
        ).fetchone()[0]
        assert ex_120 == 76200  # 76.2 kg

    # Intentar vender 80 kg con 76.2 kg se rechaza y no cambia inventario
    r_exceso = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_120, "presentacion_id": sin_envase_id, "bruto_kg": "80.0", "tara_kg": "0"}]),
            "tipo_pago": "contado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "existencia insuficiente" in r_exceso.data.decode("utf-8").lower()

    with app.app_context():
        db = get_db()
        ex_120_despues = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (prod_120,),
        ).fetchone()[0]
        assert ex_120_despues == 76200

    # Venta 2: bruto 10.5 - tara 0.5 = 10.0 kg x $95.50 = $955.00
    r_v2 = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_95, "presentacion_id": costal_id, "bruto_kg": "10.5", "tara_kg": "0.5"}]),
            "tipo_pago": "contado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html_v2 = r_v2.data.decode("utf-8")
    assert "$955.00" in html_v2
    assert "10.00" in html_v2

    # Cambiar precio de prod_120 después de la venta NO altera la nota histórica
    client.post(
        f"/catalogo/productos/{prod_120}/precio",
        data={"precio_kg": "200.00", "csrf_token": token},
        follow_redirects=True,
    )
    nota_1 = client.get("/ventas/1/nota").data.decode("utf-8")
    assert "$120.00" in nota_1
    assert "$2,856.00" in nota_1

    # Historial filtrado por fecha de hoy
    hoy = date.today().isoformat()
    hist = client.get(f"/ventas/?fecha={hoy}").data.decode("utf-8")
    assert "V-00001" in hist
    assert "V-00002" in hist


def test_venta_fiado_exige_cliente_y_permite_crear(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        prod_id = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    client.post(
        "/entradas",
        data={"producto_id": prod_id, "presentacion_id": sin_envase_id, "bruto_kg": "30", "csrf_token": token},
        follow_redirects=True,
    )

    # Fiado sin cliente se rechaza
    sin_cli = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_id, "presentacion_id": sin_envase_id, "bruto_kg": "5", "tara_kg": "0"}]),
            "tipo_pago": "fiado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "requieren seleccionar o crear un cliente" in sin_cli.data.decode("utf-8").lower()

    # Fiado creando cliente nuevo ahí mismo funciona
    con_cli = client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_id, "presentacion_id": sin_envase_id, "bruto_kg": "5", "tara_kg": "0"}]),
            "tipo_pago": "fiado",
            "nuevo_cliente_nombre": "Mariscos Don Pepe",
            "nuevo_cliente_telefono": "6671112233",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "Mariscos Don Pepe" in con_cli.data.decode("utf-8")
