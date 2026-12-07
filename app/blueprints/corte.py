from flask import Blueprint, Response, render_template, request
from app.blueprints import login_required
from app.services import generar_csv_corte, obtener_corte_dia

bp = Blueprint("corte", __name__, url_prefix="/corte")


@bp.route("/")
@login_required
def index():
    fecha = request.args.get("fecha", "").strip()
    datos = obtener_corte_dia(fecha)
    return render_template(
        "corte/index.html",
        fecha=datos["fecha"],
        resumen=datos["resumen"],
        desglose=datos["desglose"],
    )


@bp.route("/csv")
@login_required
def exportar_csv():
    fecha = request.args.get("fecha", "").strip()
    nombre, contenido = generar_csv_corte(fecha)
    return Response(
        contenido,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )
