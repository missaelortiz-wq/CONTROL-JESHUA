import os
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from app.blueprints import login_required
from app.services import obtener_datos_panel, respaldar_base_datos

bp = Blueprint("panel", __name__)


@bp.route("/")
@login_required
def inicio():
    buscar = request.args.get("buscar", "").strip()
    estado = request.args.get("estado", "").strip()
    solo_bajas = request.args.get("solo_bajas") == "1"
    datos = obtener_datos_panel(buscar=buscar, estado=estado, solo_bajas=solo_bajas)
    return render_template(
        "panel/index.html",
        resumen=datos["resumen"],
        existencias=datos["existencias"],
        ventas_tipo=datos["ventas_tipo"],
        hay_ventas_hoy=datos["hay_ventas_hoy"],
        buscar=buscar,
        estado=estado,
        solo_bajas=solo_bajas,
    )


@bp.route("/respaldar-bd", methods=["POST"])
@login_required
def respaldar_bd():
    ruta_respaldo = respaldar_base_datos(current_app.config["DATABASE"])
    nombre = os.path.basename(ruta_respaldo)
    flash(f"Respaldo guardado: {nombre} ({os.path.dirname(ruta_respaldo)})", "exito")
    return redirect(request.referrer or url_for("panel.inicio"))
