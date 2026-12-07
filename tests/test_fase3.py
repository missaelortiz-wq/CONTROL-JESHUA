from decimal import Decimal
import pytest
from app.db import get_db
from app.services import ReglaNegocioError, calcular_rendimiento_pct
from tests.conftest import extraer_csrf, iniciar_sesion


def test_calculo_rendimiento_y_rechazo_salida_mayor():
    assert calcular_rendimiento_pct(10000, 6500) == Decimal("65.00")
    assert calcular_rendimiento_pct(25000, 16250) == Decimal("65.00")

    with pytest.raises(ReglaNegocioError):
        calcular_rendimiento_pct(10000, 10500)


def test_despique_reglas_y_movimientos(app, client):
    resp = iniciar_sesion(client, "operador1", "operador123")
    token = extraer_csrf(resp.data)

    with app.app_context():
        db = get_db()
        crudo = db.execute(
            """
            SELECT p.id, p.tipo_id FROM productos p
            JOIN tipos t ON t.id = p.tipo_id
            WHERE t.nombre = 'Camarón de laguna con cabeza' AND p.estado = 'crudo'
            LIMIT 1
            """
        ).fetchone()
        limpio = db.execute(
            """
            SELECT p.id FROM productos p
            WHERE p.tipo_id = ? AND p.estado = 'limpio'
            LIMIT 1
            """,
            (crudo["tipo_id"],),
        ).fetchone()
        cocido = db.execute(
            """
            SELECT p.id FROM productos p
            WHERE p.tipo_id = ? AND p.estado = 'cocido'
            LIMIT 1
            """,
            (crudo["tipo_id"],),
        ).fetchone()
        otro_limpio = db.execute(
            """
            SELECT p.id FROM productos p
            WHERE p.tipo_id != ? AND p.estado = 'limpio'
            LIMIT 1
            """,
            (crudo["tipo_id"],),
        ).fetchone()
        sin_envase_id = db.execute("SELECT id FROM presentaciones WHERE nombre = 'Sin envase'").fetchone()["id"]

    # Cargar 50 kg de crudo
    client.post(
        "/entradas",
        data={
            "producto_id": crudo["id"],
            "presentacion_id": sin_envase_id,
            "bruto_kg": "50",
            "csrf_token": token,
        },
        follow_redirects=True,
    )

    # Salida > entrada se rechaza
    r_mayor = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "entrada_kg": "10",
            "limpio_kg": "10.5",
            "cocido_kg": "0",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "salida no puede ser mayor" in r_mayor.data.decode("utf-8").lower()

    # Distinto tipo se rechaza
    r_tipo = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": otro_limpio["id"],
            "entrada_kg": "10",
            "limpio_kg": "6.5",
            "cocido_kg": "0",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "mismo tipo" in r_tipo.data.decode("utf-8").lower()

    # Despicar más de lo que hay (60 > 50) se rechaza
    r_stock = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "entrada_kg": "60",
            "limpio_kg": "30",
            "cocido_kg": "0",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert "insuficiente" in r_stock.data.decode("utf-8").lower()

    # Despique 1 (doble salida): 10 kg crudo -> 4 kg limpio + 2.5 kg cocido = merma 3.5 kg y 65.00 %
    r1 = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "producto_cocido_id": cocido["id"],
            "entrada_kg": "10",
            "limpio_kg": "4",
            "cocido_kg": "2.5",
            "nota": "Lote 1",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html1 = r1.data.decode("utf-8")
    assert "3.50 kg" in html1
    assert "65.00 %" in html1

    # Despique 2: 25 kg -> 16.25 kg limpio = 65.00 % y merma 8.75 kg
    r2 = client.post(
        "/despique",
        data={
            "producto_crudo_id": crudo["id"],
            "producto_limpio_id": limpio["id"],
            "entrada_kg": "25",
            "limpio_kg": "16.25",
            "cocido_kg": "0",
            "nota": "Lote 2",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    html2 = r2.data.decode("utf-8")
    assert "8.75 kg" in html2
    assert "65.00 %" in html2

    # Verificar existencias exactas: 50 - 10 - 25 = 15 kg crudo; 4 + 16.25 = 20.25 kg limpio; 2.5 kg cocido
    with app.app_context():
        db = get_db()
        ex_crudo = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (crudo["id"],),
        ).fetchone()[0]
        ex_limpio = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (limpio["id"],),
        ).fetchone()[0]
        ex_cocido = db.execute(
            "SELECT COALESCE(SUM(delta_g), 0) FROM movimientos WHERE producto_id = ?",
            (cocido["id"],),
        ).fetchone()[0]
        assert ex_crudo == 15000
        assert ex_limpio == 20250
        assert ex_cocido == 2500

    # Historial y panel reflejan merma total de hoy (3.5 + 8.75 = 12.25 kg)
    panel_html = client.get("/").data.decode("utf-8")
    assert "12.25 kg" in panel_html
