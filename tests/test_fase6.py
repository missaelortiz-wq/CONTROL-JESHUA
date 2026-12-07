import json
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
