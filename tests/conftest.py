import re
import pytest
from app import create_app


@pytest.fixture
def app(tmp_path):
    db_path = tmp_path / "test_jeshua.db"
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-jeshua",
            "DATABASE": str(db_path),
        }
    )
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def extraer_csrf(html: bytes | str) -> str:
    texto = html.decode("utf-8") if isinstance(html, bytes) else html
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', texto)
    assert match, "No se encontró el token CSRF en el HTML"
    return match.group(1)


def iniciar_sesion(client, username: str, password: str):
    resp = client.get("/login")
    token = extraer_csrf(resp.data)
    return client.post(
        "/login",
        data={"username": username, "password": password, "csrf_token": token},
        follow_redirects=True,
    )
