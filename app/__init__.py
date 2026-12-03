import hmac
import os
import secrets
from flask import Flask, abort, request, session
from app.db import close_db, init_db, seed_db
from app.services import formatear_kg, formatear_pesos
from app.blueprints.auth import bp as auth_bp, cargar_usuario_actual
from app.blueprints.panel import bp as panel_bp


def generar_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or "control-jeshua-dev-secret-key",
        DATABASE=os.path.join(app.instance_path, "jeshua.db"),
    )
    if config:
        app.config.update(config)

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()
        seed_db()

    @app.before_request
    def verificar_csrf_y_sesion():
        cargar_usuario_actual()
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            esperado = session.get("_csrf_token")
            recibido = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not esperado or not recibido or not hmac.compare_digest(esperado, recibido):
                abort(403, description="Token CSRF inválido o faltante.")

    @app.context_processor
    def inyectar_helpers():
        return {
            "csrf_token": generar_csrf_token,
        }

    app.jinja_env.filters["kg"] = formatear_kg
    app.jinja_env.filters["pesos"] = formatear_pesos

    app.register_blueprint(auth_bp)
    app.register_blueprint(panel_bp)

    return app
