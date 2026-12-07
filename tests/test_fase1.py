import pytest
from app.db import get_db, transaccion_inmediata
from app.blueprints import role_required
from tests.conftest import extraer_csrf, iniciar_sesion


def test_semilla_inicial(app):
    with app.app_context():
        db = get_db()
        usuarios = {r["username"]: r["rol"] for r in db.execute("SELECT username, rol FROM usuarios").fetchall()}
        assert usuarios == {
            "admin": "administrador",
            "operador1": "operador",
            "operador2": "operador",
        }
        tipos = [r["nombre"] for r in db.execute("SELECT nombre FROM tipos ORDER BY id").fetchall()]
        assert tipos == [
            "Camarón de laguna con cabeza",
            "Camarón chico de laguna con cabeza",
            "Camarón de mar sin cabeza",
            "Camarón de mar con cabeza",
            "Camarón grande de mar con cabeza",
            "Camarón piojo sin cabeza",
        ]
        tallas = [r["nombre"] for r in db.execute("SELECT nombre FROM tallas ORDER BY orden").fetchall()]
        assert tallas == ["Chico", "Mediano", "Grande"]
        pres = {r["nombre"]: r["tara_g"] for r in db.execute("SELECT nombre, tara_g FROM presentaciones").fetchall()}
        assert pres == {"Caja": 1200, "Costal": 500, "Sin envase": 0}


def test_panel_requiere_login(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_csrf_obligatorio_en_post(client):
    resp = client.post("/login", data={"username": "admin", "password": "admin123"})
    assert resp.status_code == 403


def test_login_roles_y_logout(client):
    resp_bad = client.get("/login")
    token = extraer_csrf(resp_bad.data)
    fail = client.post("/login", data={"username": "admin", "password": "mal", "csrf_token": token})
    assert fail.status_code == 401
    assert "incorrectos" in fail.data.decode("utf-8")

    ok = iniciar_sesion(client, "operador1", "operador123")
    assert ok.status_code == 200
    html = ok.data.decode("utf-8")
    assert "Panel general" in html
    assert "Operador" in html

    token_out = extraer_csrf(ok.data)
    out = client.post("/logout", data={"csrf_token": token_out}, follow_redirects=True)
    assert out.status_code == 200
    assert "Iniciar sesión" in out.data.decode("utf-8") or "Entrar" in out.data.decode("utf-8")


def test_proteccion_por_rol(app, client):
    @app.route("/solo-admin")
    @role_required("administrador")
    def solo_admin():
        return "ok"

    iniciar_sesion(client, "operador1", "operador123")
    assert client.get("/solo-admin").status_code == 403

    token_out = extraer_csrf(client.get("/").data)
    client.post("/logout", data={"csrf_token": token_out})

    iniciar_sesion(client, "admin", "admin123")
    assert client.get("/solo-admin").status_code == 200


def test_panel_tarjetas_existencias_y_filtros(client):
    resp = iniciar_sesion(client, "admin", "admin123")
    html = resp.data.decode("utf-8")
    assert "Kg en existencia" in html
    assert "Ventas de hoy" in html
    assert "Merma de hoy" in html
    assert "Fiado pendiente" in html
    assert "Ventas de hoy por tipo" in html

    filtrado = client.get("/?buscar=laguna&estado=crudo")
    assert filtrado.status_code == 200
    fhtml = filtrado.data.decode("utf-8")
    assert "Camarón de laguna con cabeza" in fhtml


def test_transaccion_inmediata_rollback(app):
    with app.app_context():
        db = get_db()
        antes = db.execute("SELECT COUNT(*) FROM tipos").fetchone()[0]
        with pytest.raises(RuntimeError):
            with transaccion_inmediata():
                db.execute("INSERT INTO tipos (nombre) VALUES ('Temporal')")
                raise RuntimeError("fallo simulado")
        despues = db.execute("SELECT COUNT(*) FROM tipos").fetchone()[0]
        assert despues == antes
