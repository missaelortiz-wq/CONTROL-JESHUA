from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from app import repositories as repo
from app.blueprints import login_required
from app.services import (
    ReglaNegocioError,
    clasificar_existencias,
    formatear_kg,
    registrar_entrada_mercancia,
)

bp = Blueprint("inventario", __name__)


@bp.route("/entradas", methods=["GET", "POST"])
@login_required
def entradas():
    if request.method == "POST":
        try:
            producto_id = int(request.form.get("producto_id", 0))
            presentacion_id = int(request.form.get("presentacion_id", 0))
            bruto_kg = request.form.get("bruto_kg", "")
            nota = request.form.get("nota", "")
            modo_peso = request.form.get("modo_peso", "").strip()
            cantidad_envases = request.form.get("cantidad_envases")
            peso_envase_kg = request.form.get("peso_envase_kg")
            pesos_uno = request.form.get("pesos_uno")
            incluye_envase = request.form.get("incluye_envase") in ("1", "true", "on", "si")
            res = registrar_entrada_mercancia(
                producto_id=producto_id,
                presentacion_id=presentacion_id,
                bruto_kg_str=bruto_kg,
                usuario_id=g.usuario["id"],
                nota=nota,
                modo_peso=modo_peso,
                cantidad_envases=cantidad_envases,
                peso_envase_kg=peso_envase_kg,
                pesos_uno=pesos_uno,
                incluye_envase=incluye_envase,
            )
            flash(f"Entrada registrada por {formatear_kg(res['neto_g'])} kg netos.", "exito")
            if res["aviso"]:
                flash(res["aviso"], "aviso")
            return redirect(url_for("inventario.entradas"))
        except (ValueError, ReglaNegocioError) as err:
            flash(str(err), "error")

    productos_crudos = repo.listar_productos(estado="crudo")
    presentaciones = repo.listar_presentaciones()
    recientes = repo.listar_entradas_recientes()
    return render_template(
        "inventario/entradas.html",
        productos=productos_crudos,
        presentaciones=presentaciones,
        recientes=recientes,
    )


@bp.route("/existencias")
@login_required
def existencias():
    buscar = request.args.get("buscar", "").strip()
    estado = request.args.get("estado", "").strip()
    solo_bajas = request.args.get("solo_bajas") == "1"
    lista = clasificar_existencias(
        repo.listar_existencias(buscar=buscar, estado=estado, solo_bajas=solo_bajas)
    )
    return render_template(
        "inventario/existencias.html",
        existencias=lista,
        buscar=buscar,
        estado=estado,
        solo_bajas=solo_bajas,
    )
