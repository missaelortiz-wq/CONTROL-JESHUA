from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from app.blueprints import login_required
from app.services import (
    ReglaNegocioError,
    formatear_kg,
    obtener_datos_despique,
    registrar_despique,
)

bp = Blueprint("despique", __name__)


@bp.route("/despique", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        try:
            crudo_id = int(request.form.get("producto_crudo_id", 0))
            limpio_id = int(request.form.get("producto_limpio_id", 0))
            entrada_kg = request.form.get("entrada_kg", "")
            salida_kg = request.form.get("salida_kg", "")
            nota = request.form.get("nota", "")
            res = registrar_despique(
                producto_crudo_id=crudo_id,
                producto_limpio_id=limpio_id,
                entrada_kg_str=entrada_kg,
                salida_kg_str=salida_kg,
                usuario_id=g.usuario["id"],
                nota=nota,
            )
            flash(
                f"Despique registrado: merma {formatear_kg(res['merma_g'])} kg · rendimiento {res['rendimiento_pct']} %.",
                "exito",
            )
            return redirect(url_for("despique.index"))
        except (ValueError, ReglaNegocioError) as err:
            flash(str(err), "error")

    datos = obtener_datos_despique()
    return render_template(
        "despique/index.html",
        crudos=datos["crudos"],
        limpios=datos["limpios"],
        historial=datos["historial"],
        promedios=datos["promedios"],
    )
