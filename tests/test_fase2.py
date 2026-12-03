import os
from app.db import get_db
from app.services import ReglaNegocioError, calcular_peso_neto, respaldar_base_datos
from app import ruta_bd_por_defecto
from tests.conftest import extraer_csrf, iniciar_sesion
import pytest


def test_calculo_neto_y_tara_invalida():
    assert calcular_peso_neto(25000, 1200) == 23800
    assert calcular_peso_neto(10500, 500) == 10000

    with pytest.raises(ReglaNegocioError):
        calcular_peso_neto(1200, 1200)

    with pytest.raises(ReglaNegocioError):
        calcular_peso_neto(800, 1200)


def test_solo_admin_entra_al_catalogo(client):
    iniciar_sesion(client, "operador1", "operador123")
    assert client.get("/catalogo/").status_code == 403

    token = extraer_csrf(client.get("/").data)
    resp = client.post(
        "/catalogo/tipos",
        data={"nombre": "NuevoTipo", "csrf_token": token},
    )
    assert resp.status_code == 403


def test_admin_gestiona_catalogo_completo(app, client):
    resp = iniciar_sesion(client, "admin", "admin123")
    assert client.get("/catalogo/").status_code == 200
    token = extraer_csrf(resp.data)

    r_tipo = client.post(
        "/catalogo/tipos",
        data={"nombre": "Pata Amarilla", "csrf_token": token},
        follow_redirects=True,
    )
    assert r_tipo.status_code == 200
    assert "Pata Amarilla" in r_tipo.data.decode("utf-8")

    with app.app_context():
        db = get_db()
        tipo_id = db.execute("SELECT id FROM tipos WHERE nombre = 'Pata Amarilla'").fetchone()["id"]
        caja_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Caja'").fetchone()["id"]
        prod_id = db.execute("SELECT id FROM productos LIMIT 1").fetchone()["id"]

    client.post(
        f"/catalogo/tipos/{tipo_id}/renombrar",
        data={"nombre": "Pata Dorada", "csrf_token": token},
        follow_redirects=True,
    )
    client.post(
        "/catalogo/tallas",
        data={"nombre": "Jumbo", "orden": "4", "csrf_token": token},
        follow_redirects=True,
    )
    client.post(
        "/catalogo/presentaciones",
        data={"nombre": "Tina", "tara_kg": "1.500", "csrf_token": token},
        follow_redirects=True,
    )
    client.post(
        f"/catalogo/presentaciones/{caja_id}/tara",
        data={"tara_kg": "1.250", "csrf_token": token},
        follow_redirects=True,
    )

    with app.app_context():
        db = get_db()
        talla_id = db.execute("SELECT id FROM tallas WHERE nombre = 'Jumbo'").fetchone()["id"]
        assert db.execute("SELECT nombre FROM tipos WHERE id = ?", (tipo_id,)).fetchone()["nombre"] == "Pata Dorada"
        assert db.execute("SELECT tara_g FROM presentaciones WHERE id = ?", (caja_id,)).fetchone()["tara_g"] == 1250
        assert db.execute("SELECT tara_g FROM presentaciones WHERE nombre = 'Tina'").fetchone()["tara_g"] == 1500

    client.post(
        "/catalogo/productos",
        data={"tipo_id": tipo_id, "talla_id": talla_id, "estado": "crudo", "precio_kg": "210.50", "csrf_token": token},
        follow_redirects=True,
    )
    client.post(
        f"/catalogo/productos/{prod_id}/precio",
        data={"precio_kg": "135.75", "csrf_token": token},
        follow_redirects=True,
    )

    with app.app_context():
        db = get_db()
        nuevo = db.execute(
            "SELECT precio_kg_c FROM productos WHERE tipo_id = ? AND talla_id = ? AND estado = 'crudo'",
            (tipo_id, talla_id),
        ).fetchone()
        assert nuevo["precio_kg_c"] == 21050
        editado = db.execute("SELECT precio_kg_c FROM productos WHERE id = ?", (prod_id,)).fetchone()
        assert editado["precio_kg_c"] == 13575


def test_entrada_100kg_y_rechazo_tara_mayor_igual_bruto(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        prod_id = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]
        caja_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Caja'").fetchone()["id"]

    # Tara >= bruto se rechaza
    rechazo = client.post(
        "/entradas",
        data={
            "producto_id": prod_id,
            "presentacion_id": caja_id,
            "bruto_kg": "1.200",
            "nota": "Prueba inválida",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "tara debe ser menor" in rechazo.data.decode("utf-8").lower()

    # Entrada de 100 kg deja 100 kg de existencia
    ok = client.post(
        "/entradas",
        data={
            "producto_id": prod_id,
            "presentacion_id": sin_envase_id,
            "bruto_kg": "100",
            "nota": "Lote inicial",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "100.00 kg" in ok.data.decode("utf-8")

    with app.app_context():
        db = get_db()
        total_g = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (prod_id,),
        ).fetchone()[0]
        assert total_g == 100000

    # Existencias muestra 100.00 y alertas de < 5 kg / 0 kg
    ex_html = client.get("/existencias").data.decode("utf-8")
    assert "100.00" in ex_html
    assert "Sin existencia" in ex_html


def test_existencias_alertas_y_respaldo_bd(app, client, tmp_path, monkeypatch):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        prod_id = db.execute("SELECT id FROM productos WHERE estado = 'crudo' LIMIT 1").fetchone()["id"]
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    client.post(
        "/entradas",
        data={"producto_id": prod_id, "presentacion_id": sin_envase_id, "bruto_kg": "4.500", "csrf_token": token},
        follow_redirects=True,
    )

    bajas_html = client.get("/existencias?solo_bajas=1").data.decode("utf-8")
    assert "Existencia baja" in bajas_html

    ruta_respaldo = respaldar_base_datos(app.config["DATABASE"], str(tmp_path / "backups"))
    assert os.path.isfile(ruta_respaldo)
    assert "control_jeshua_" in os.path.basename(ruta_respaldo)

    post_respaldo = client.post("/respaldar-bd", data={"csrf_token": token}, follow_redirects=True)
    assert "Respaldo guardado" in post_respaldo.data.decode("utf-8")

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    ruta_def = ruta_bd_por_defecto(str(tmp_path))
    assert ruta_def == os.path.join(str(tmp_path), "ControlJeshua", "control_jeshua.db")
