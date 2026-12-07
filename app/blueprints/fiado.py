from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from app.blueprints import login_required
from app.services import (
    ReglaNegocioError,
    formatear_pesos,
    listar_clientes_fiado,
    obtener_detalle_fiado_cliente,
    registrar_abono,
)

bp = Blueprint("fiado", __name__, url_prefix="/fiado")


@bp.route("/")
@login_required
def index():
    clientes = listar_clientes_fiado()
    return render_template("fiado/index.html", clientes=clientes)


@bp.route("/<int:cliente_id>")
@login_required
def detalle(cliente_id: int):
    datos = obtener_detalle_fiado_cliente(cliente_id)
    if not datos:
        abort(404, description="Cliente no encontrado.")
    return render_template(
        "fiado/detalle.html",
        cliente=datos["cliente"],
        ventas=datos["ventas"],
        abonos=datos["abonos"],
        saldo_total_c=datos["saldo_total_c"],
    )


@bp.route("/abonos", methods=["POST"])
@login_required
def abonar():
    cliente_id_redirect = request.form.get("cliente_id", "").strip()
    try:
        venta_id = int(request.form.get("venta_id", 0))
        monto = request.form.get("monto", "")
        nota = request.form.get("nota", "")
        res = registrar_abono(
            venta_id=venta_id,
            monto_pesos_str=monto,
            usuario_id=g.usuario["id"],
            nota=nota,
        )
        flash(
            f"Abono de {formatear_pesos(res['monto_c'])} aplicado a {res['folio']}. Saldo restante: {formatear_pesos(res['nuevo_saldo_c'])}.",
            "exito",
        )
        return redirect(url_for("fiado.detalle", cliente_id=res["cliente_id"]))
    except (ValueError, ReglaNegocioError) as err:
        flash(str(err), "error")
        if cliente_id_redirect.isdigit():
            return redirect(url_for("fiado.detalle", cliente_id=int(cliente_id_redirect)))
        return redirect(url_for("fiado.index"))
