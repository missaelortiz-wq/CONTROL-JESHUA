from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from app import repositories as repo
from app.services import autenticar_usuario

bp = Blueprint("auth", __name__)


def cargar_usuario_actual():
    uid = session.get("usuario_id")
    if uid is None:
        g.usuario = None
    else:
        g.usuario = repo.obtener_usuario_por_id(uid)
        if g.usuario is None:
            session.clear()


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario is not None:
        return redirect(url_for("panel.inicio"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        usuario = autenticar_usuario(username, password)
        if usuario is None:
            flash("Usuario o contraseña incorrectos.", "error")
            return render_template("auth/login.html", username=username), 401

        csrf = session.get("_csrf_token")
        session.clear()
        if csrf:
            session["_csrf_token"] = csrf
        session["usuario_id"] = usuario["id"]
        flash(f"Bienvenido, {usuario['nombre']}.", "exito")
        return redirect(url_for("panel.inicio"))

    return render_template("auth/login.html", username="")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("auth.login"))
