import json
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from app import repositories as repo
from app.blueprints import login_required
from app.services import ReglaNegocioError, registrar_venta

bp = Blueprint("ventas", __name__, url_prefix="/ventas")


def _extraer_lineas_formulario():
    items_json = request.form.get("items_json", "").strip()
    if items_json:
        try:
            datos = json.loads(items_json)
            if not isinstance(datos, list):
                raise ReglaNegocioError("Formato de carrito inválido.")
            return datos
        except json.JSONDecodeError as exc:
            raise ReglaNegocioError("No se pudieron leer las líneas de la venta.") from exc

    productos = request.form.getlist("producto_id")
    presentaciones = request.form.getlist("presentacion_id")
    brutos = request.form.getlist("bruto_kg")
    taras = request.form.getlist("tara_kg")
    lineas = []
    for i, pid in enumerate(productos):
        pres_id = presentaciones[i] if i < len(presentaciones) else ""
        bruto = brutos[i] if i < len(brutos) else ""
        tara = taras[i] if i < len(taras) else ""
        lineas.append(
            {
                "producto_id": pid,
                "presentacion_id": pres_id,
                "bruto_kg": bruto,
                "tara_kg": tara,
            }
        )
    return lineas


@bp.route("/nueva", methods=["GET", "POST"])
@login_required
def nueva():
    if request.method == "POST":
        try:
            lineas = _extraer_lineas_formulario()
            tipo_pago = request.form.get("tipo_pago", "contado")
            cli_raw = request.form.get("cliente_id", "").strip()
            cliente_id = int(cli_raw) if cli_raw else None
            nuevo_cliente = request.form.get("nuevo_cliente_nombre", "")
            nuevo_tel = request.form.get("nuevo_cliente_telefono", "")
            venta_id = registrar_venta(
                lineas=lineas,
                tipo_pago=tipo_pago,
                cliente_id=cliente_id,
                nuevo_cliente_nombre=nuevo_cliente,
                nuevo_cliente_tel=nuevo_tel,
                usuario_id=g.usuario["id"],
            )
            flash("Venta registrada correctamente.", "exito")
            return redirect(url_for("ventas.nota", venta_id=venta_id))
        except (ValueError, ReglaNegocioError) as err:
            flash(str(err), "error")

    productos = repo.listar_productos_con_existencia()
    presentaciones = repo.listar_presentaciones()
    clientes = repo.listar_clientes()
    return render_template(
        "ventas/nueva.html",
        productos=productos,
        presentaciones=presentaciones,
        clientes=clientes,
    )


@bp.route("/")
@login_required
def historial():
    fecha = request.args.get("fecha", "").strip()
    tipo_pago = request.args.get("tipo_pago", "").strip()
    ventas = repo.listar_ventas(fecha=fecha, tipo_pago=tipo_pago)
    return render_template(
        "ventas/historial.html",
        ventas=ventas,
        fecha=fecha,
        tipo_pago=tipo_pago,
    )


@bp.route("/<int:venta_id>/nota")
@login_required
def nota(venta_id: int):
    venta, detalles = repo.obtener_venta_con_detalle(venta_id)
    if not venta:
        abort(404, description="Nota de venta no encontrada.")
    return render_template("ventas/nota.html", venta=venta, detalles=detalles)
