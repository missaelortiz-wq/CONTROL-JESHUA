import hmac
import os
import secrets
import sys
from flask import Flask, abort, request, session
from app.db import close_db, init_db, seed_db
from app.services import formatear_envases, formatear_kg, formatear_pesos
from app.blueprints.auth import bp as auth_bp, cargar_usuario_actual
from app.blueprints.panel import bp as panel_bp
from app.blueprints.catalogo import bp as catalogo_bp
from app.blueprints.inventario import bp as inventario_bp
from app.blueprints.despique import bp as despique_bp
from app.blueprints.ventas import bp as ventas_bp
from app.blueprints.corte import bp as corte_bp
from app.blueprints.fiado import bp as fiado_bp
from app.blueprints.ajustes import bp as ajustes_bp


def generar_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def ruta_bd_por_defecto(instance_path: str) -> str:
    base = os.environ.get("LOCALAPPDATA") or instance_path
    return os.path.join(base, "ControlJeshua", "control_jeshua.db")


def create_app(config: dict | None = None) -> Flask:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_pkg = os.path.join(sys._MEIPASS, "app")
        app = Flask(
            __name__,
            instance_relative_config=True,
            template_folder=os.path.join(base_pkg, "templates"),
            static_folder=os.path.join(base_pkg, "static"),
        )
    else:
        app = Flask(__name__, instance_relative_config=True)

    os.makedirs(app.instance_path, exist_ok=True)

    db_default = (
        ruta_bd_por_defecto(app.instance_path)
        if not config or "DATABASE" not in config
        else config["DATABASE"]
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or "control-jeshua-dev-secret-key",
        DATABASE=db_default,
    )
    if config:
        app.config.update(config)

    db_dir = os.path.dirname(os.path.abspath(app.config["DATABASE"]))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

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
    app.jinja_env.filters["envases"] = formatear_envases

    app.register_blueprint(auth_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(catalogo_bp)
    app.register_blueprint(inventario_bp)
    app.register_blueprint(despique_bp)
    app.register_blueprint(ventas_bp)
    app.register_blueprint(corte_bp)
    app.register_blueprint(fiado_bp)
    app.register_blueprint(ajustes_bp)

    return app
