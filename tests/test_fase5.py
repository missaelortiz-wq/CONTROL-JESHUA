import json
from datetime import date
from app.db import get_db
from tests.conftest import extraer_csrf, iniciar_sesion


def test_fiado_abono_y_corte_del_dia_y_csv(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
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

    # Cargar inventario suficiente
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

    # Venta 1 (fiado): 23.8 kg x $120 = $2,856.00
    client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_120, "presentacion_id": caja_id, "bruto_kg": "25.0", "tara_kg": "1.2"}]),
            "tipo_pago": "fiado",
            "nuevo_cliente_nombre": "Restaurant El Pacífico",
            "csrf_token": token,
        },
        follow_redirects=True,
    )

    # Venta 2 (contado): 10.0 kg x $95.50 = $955.00
    client.post(
        "/ventas/nueva",
        data={
            "items_json": json.dumps([{"producto_id": prod_95, "presentacion_id": costal_id, "bruto_kg": "10.5", "tara_kg": "0.5"}]),
            "tipo_pago": "contado",
            "csrf_token": token,
        },
        follow_redirects=True,
    )

    with app.app_context():
        db = get_db()
        cli_id = db.execute("SELECT id FROM clientes WHERE nombre = 'Restaurant El Pacífico'").fetchone()["id"]
        venta_fiado_id = db.execute("SELECT id FROM ventas WHERE tipo_pago = 'fiado'").fetchone()["id"]

    # Abono de $1,000.00 deja saldo $1,856.00
    r_abono = client.post(
        "/fiado/abonos",
        data={
            "cliente_id": cli_id,
            "venta_id": venta_fiado_id,
            "monto": "1000",
            "nota": "Primer abono",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html_abono = r_abono.data.decode("utf-8")
    assert "$1,856.00" in html_abono

    # Abono mayor al saldo ($1,857.00) se rechaza
    r_mayor = client.post(
        "/fiado/abonos",
        data={
            "cliente_id": cli_id,
            "venta_id": venta_fiado_id,
            "monto": "1857",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "supera el saldo pendiente" in r_mayor.data.decode("utf-8").lower()

    # Lista de clientes con fiado
    fiado_html = client.get("/fiado/").data.decode("utf-8")
    assert "Restaurant El Pacífico" in fiado_html
    assert "$1,856.00" in fiado_html

    # Corte del día: $3,811.00 y 33.80 kg
    hoy = date.today().isoformat()
    corte_html = client.get(f"/corte/?fecha={hoy}").data.decode("utf-8")
    assert "$3,811.00" in corte_html
    assert "33.80 kg" in corte_html
    assert "$955.00" in corte_html
    assert "$2,856.00" in corte_html
    assert "$1,000.00" in corte_html

    # Exportar a CSV
    csv_resp = client.get(f"/corte/csv?fecha={hoy}")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    csv_texto = csv_resp.data.decode("utf-8-sig")
    assert "$3,811.00" in csv_texto
    assert "33.80" in csv_texto


def test_ajuste_inventario_solo_admin(app, client):
    resp_op = iniciar_sesion(client, "operador1", "operador123")
    token_op = extraer_csrf(resp_op.data)
    assert client.get("/ajustes/").status_code == 403
    assert client.post("/ajustes/", data={"producto_id": 1, "conteo_kg": "10", "nota": "x", "csrf_token": token_op}).status_code == 403

    client.post("/logout", data={"csrf_token": token_op})
    resp_ad = iniciar_sesion(client, "admin", "admin123")
    token_ad = extraer_csrf(resp_ad.data)

    with app.app_context():
        db = get_db()
        prod_id = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    client.post(
        "/entradas",
        data={"producto_id": prod_id, "presentacion_id": sin_envase_id, "bruto_kg": "50", "csrf_token": token_ad},
        follow_redirects=True,
    )

    r_aj = client.post(
        "/ajustes/",
        data={
            "producto_id": prod_id,
            "conteo_kg": "48.250",
            "nota": "Merma por hielo derretido",
            "csrf_token": token_ad,
        },
        follow_redirects=True,
    )
    html_aj = r_aj.data.decode("utf-8")
    assert "Merma por hielo derretido" in html_aj
    assert "Administrador General" in html_aj

    with app.app_context():
        db = get_db()
        ex = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (prod_id,),
        ).fetchone()[0]
        assert ex == 48250
