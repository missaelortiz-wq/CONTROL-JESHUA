from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from app import repositories as repo
from app.blueprints import role_required
from app.services import ReglaNegocioError, formatear_kg, registrar_ajuste_inventario

bp = Blueprint("ajustes", __name__, url_prefix="/ajustes")


@bp.route("/", methods=["GET", "POST"])
@role_required("administrador")
def index():
    if request.method == "POST":
        try:
            producto_id = int(request.form.get("producto_id", 0))
            conteo_kg = request.form.get("conteo_kg", "")
            nota = request.form.get("nota", "")
            delta_g = registrar_ajuste_inventario(
                producto_id=producto_id,
                conteo_kg_str=conteo_kg,
                nota=nota,
                usuario_id=g.usuario["id"],
            )
            signo = "+" if delta_g > 0 else ""
            flash(f"Ajuste aplicado ({signo}{formatear_kg(delta_g)} kg).", "exito")
            return redirect(url_for("ajustes.index"))
        except (ValueError, ReglaNegocioError) as err:
            flash(str(err), "error")

    productos = repo.listar_productos_con_existencia()
    ajustes = repo.listar_ajustes_recientes()
    return render_template("ajustes/index.html", productos=productos, ajustes=ajustes)
