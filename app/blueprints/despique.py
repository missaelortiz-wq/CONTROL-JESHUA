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
            limpio_raw = request.form.get("producto_limpio_id", "").strip()
            cocido_raw = request.form.get("producto_cocido_id", "").strip()
            entrada_kg = request.form.get("entrada_kg", "")
            limpio_kg = request.form.get("limpio_kg", "").strip() or "0"
            cocido_kg = request.form.get("cocido_kg", "").strip() or "0"
            nota = request.form.get("nota", "")
            res = registrar_despique(
                producto_crudo_id=crudo_id,
                entrada_kg_str=entrada_kg,
                usuario_id=g.usuario["id"],
                producto_limpio_id=int(limpio_raw) if limpio_raw else None,
                limpio_kg_str=limpio_kg,
                producto_cocido_id=int(cocido_raw) if cocido_raw else None,
                cocido_kg_str=cocido_kg,
                nota=nota,
            )
            flash(
                f"Despique registrado: limpio {formatear_kg(res['limpio_g'])} kg · cocido {formatear_kg(res['cocido_g'])} kg · merma {formatear_kg(res['merma_g'])} kg · rendimiento {res['rendimiento_pct']} %.",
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
        cocidos=datos["cocidos"],
        historial=datos["historial"],
        promedios=datos["promedios"],
    )
