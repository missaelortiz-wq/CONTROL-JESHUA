from flask import Blueprint, flash, redirect, render_template, request, url_for
from app import repositories as repo
from app.blueprints import role_required
from app.services import (
    ReglaNegocioError,
    crear_presentacion,
    crear_producto,
    crear_talla,
    crear_tipo,
    editar_precio_producto,
    editar_presentacion,
    renombrar_tipo,
)

bp = Blueprint("catalogo", __name__, url_prefix="/catalogo")


@bp.route("/")
@role_required("administrador")
def index():
    return render_template(
        "catalogo/index.html",
        tipos=repo.listar_tipos(),
        tallas=repo.listar_tallas(),
        presentaciones=repo.listar_presentaciones(),
        productos=repo.listar_productos(),
    )


@bp.route("/tipos", methods=["POST"])
@role_required("administrador")
def nuevo_tipo():
    try:
        crear_tipo(request.form.get("nombre", ""))
        flash("Tipo de camarón creado correctamente.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/tipos/<int:tipo_id>/renombrar", methods=["POST"])
@role_required("administrador")
def editar_tipo(tipo_id: int):
    try:
        renombrar_tipo(tipo_id, request.form.get("nombre", ""))
        flash("Tipo de camarón renombrado.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/tallas", methods=["POST"])
@role_required("administrador")
def nueva_talla():
    try:
        crear_talla(request.form.get("nombre", ""), request.form.get("orden", "0"))
        flash("Talla creada correctamente.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/presentaciones", methods=["POST"])
@role_required("administrador")
def nueva_presentacion():
    try:
        crear_presentacion(
            request.form.get("nombre", ""),
            request.form.get("tara_kg", "0"),
            request.form.get("peso_min_kg", "0"),
            request.form.get("peso_max_kg", "0"),
        )
        flash("Presentación creada correctamente.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/presentaciones/<int:presentacion_id>/tara", methods=["POST"])
@role_required("administrador")
def actualizar_tara(presentacion_id: int):
    try:
        editar_presentacion(
            presentacion_id,
            request.form.get("tara_kg", "0"),
            request.form.get("peso_min_kg"),
            request.form.get("peso_max_kg"),
        )
        flash("Presentación actualizada correctamente.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/productos", methods=["POST"])
@role_required("administrador")
def nuevo_producto():
    try:
        tipo_id = int(request.form.get("tipo_id", 0))
        talla_id = int(request.form.get("talla_id", 0))
        estado = request.form.get("estado", "")
        precio_kg = request.form.get("precio_kg", "0")
        crear_producto(tipo_id, talla_id, estado, precio_kg)
        flash("Producto agregado al catálogo.", "exito")
    except (ValueError, ReglaNegocioError) as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))


@bp.route("/productos/<int:producto_id>/precio", methods=["POST"])
@role_required("administrador")
def actualizar_precio(producto_id: int):
    try:
        editar_precio_producto(producto_id, request.form.get("precio_kg", "0"))
        flash("Precio por kilogramo actualizado.", "exito")
    except ReglaNegocioError as err:
        flash(str(err), "error")
    return redirect(url_for("catalogo.index"))
