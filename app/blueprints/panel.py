from flask import Blueprint, render_template, request
from app.blueprints import login_required
from app.services import obtener_datos_panel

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
