from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import os
import sqlite3
from werkzeug.security import check_password_hash
from app import repositories as repo
from app.db import transaccion_inmediata

MIL = Decimal("1000")
CIEN = Decimal("100")
UMBRAL_BAJO_G = 5000


class ReglaNegocioError(ValueError):
    pass


def kg_a_gramos(kg_str: str | float | Decimal) -> int:
    try:
        val = Decimal(str(kg_str).strip().replace(",", ""))
    except (InvalidOperation, ValueError) as exc:
        raise ReglaNegocioError("Captura un peso válido en kilogramos.") from exc
    return int((val * MIL).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pesos_a_centavos(pesos_str: str | float | Decimal) -> int:
    try:
        val = Decimal(str(pesos_str).strip().replace(",", ""))
    except (InvalidOperation, ValueError) as exc:
        raise ReglaNegocioError("Captura un monto válido en pesos.") from exc
    return int((val * CIEN).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def formatear_kg(gramos: int) -> str:
    d = (Decimal(gramos) / MIL).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    if gramos % 10 == 0:
        d = d.quantize(Decimal("0.01"))
    return f"{d:,.3f}" if gramos % 10 != 0 else f"{d:,.2f}"


def formatear_pesos(centavos: int) -> str:
    d = (Decimal(centavos) / CIEN).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"${d:,.2f}"


def autenticar_usuario(username: str, password: str):
    u = repo.obtener_usuario_por_username(username.strip())
    if not u or not check_password_hash(u["password_hash"], password):
        return None
    return dict(u)


def clasificar_existencias(existencias_raw) -> list[dict]:
    existencias = []
    for row in existencias_raw:
        item = dict(row)
        eg = item["existencia_g"]
        if eg <= 0:
            item["nivel_stock"] = "agotado"
            item["nivel_texto"] = "Sin existencia"
        elif eg < UMBRAL_BAJO_G:
            item["nivel_stock"] = "bajo"
            item["nivel_texto"] = "Existencia baja"
        else:
            item["nivel_stock"] = "normal"
            item["nivel_texto"] = "Normal"
        existencias.append(item)
    return existencias


def obtener_datos_panel(buscar: str = "", estado: str = "", solo_bajas: bool = False):
    resumen = repo.resumen_panel_hoy()
    existencias = clasificar_existencias(
        repo.listar_existencias(buscar=buscar, estado=estado, solo_bajas=solo_bajas)
    )

    ventas_tipo_raw = repo.ventas_por_tipo_hoy()
    max_importe = max((r["importe_c"] for r in ventas_tipo_raw), default=0)
    ventas_tipo = []
    for r in ventas_tipo_raw:
        pct = 0
        if max_importe > 0 and r["importe_c"] > 0:
            pct = max(4, round((r["importe_c"] * 100) / max_importe))
        ventas_tipo.append({
            "tipo": r["tipo"],
            "importe_c": r["importe_c"],
            "neto_g": r["neto_g"],
            "porcentaje_barra": pct,
        })

    return {
        "resumen": resumen,
        "existencias": existencias,
        "ventas_tipo": ventas_tipo,
        "hay_ventas_hoy": max_importe > 0,
    }


def calcular_peso_neto(bruto_g: int, tara_g: int) -> int:
    if bruto_g <= 0:
        raise ReglaNegocioError("El peso bruto debe ser mayor a cero.")
    if tara_g < 0:
        raise ReglaNegocioError("La tara no puede ser negativa.")
    if tara_g >= bruto_g:
        raise ReglaNegocioError("La tara debe ser menor que el peso bruto.")
    return bruto_g - tara_g


def crear_tipo(nombre: str) -> int:
    limpio = nombre.strip()
    if not limpio:
        raise ReglaNegocioError("El nombre del tipo de camarón es obligatorio.")
    try:
        with transaccion_inmediata():
            return repo.crear_tipo(limpio)
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError(f"Ya existe el tipo '{limpio}'.") from exc


def renombrar_tipo(tipo_id: int, nuevo_nombre: str) -> None:
    limpio = nuevo_nombre.strip()
    if not limpio:
        raise ReglaNegocioError("El nuevo nombre del tipo es obligatorio.")
    try:
        with transaccion_inmediata():
            if repo.renombrar_tipo(tipo_id, limpio) == 0:
                raise ReglaNegocioError("Tipo de camarón no encontrado.")
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError(f"Ya existe el tipo '{limpio}'.") from exc


def crear_talla(nombre: str, orden_str: str = "0") -> int:
    limpio = nombre.strip()
    if not limpio:
        raise ReglaNegocioError("El nombre de la talla es obligatorio.")
    try:
        orden = int(orden_str or 0)
    except ValueError as exc:
        raise ReglaNegocioError("El orden de la talla debe ser un número entero.") from exc
    try:
        with transaccion_inmediata():
            return repo.crear_talla(limpio, orden)
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError(f"Ya existe la talla '{limpio}'.") from exc


def crear_presentacion(nombre: str, tara_kg_str: str) -> int:
    limpio = nombre.strip()
    if not limpio:
        raise ReglaNegocioError("El nombre de la presentación es obligatorio.")
    tara_g = kg_a_gramos(tara_kg_str)
    if tara_g < 0:
        raise ReglaNegocioError("La tara no puede ser negativa.")
    try:
        with transaccion_inmediata():
            return repo.crear_presentacion(limpio, tara_g)
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError(f"Ya existe la presentación '{limpio}'.") from exc


def editar_tara_presentacion(presentacion_id: int, tara_kg_str: str) -> None:
    tara_g = kg_a_gramos(tara_kg_str)
    if tara_g < 0:
        raise ReglaNegocioError("La tara no puede ser negativa.")
    with transaccion_inmediata():
        if repo.actualizar_tara_presentacion(presentacion_id, tara_g) == 0:
            raise ReglaNegocioError("Presentación no encontrada.")


def crear_producto(tipo_id: int, talla_id: int, estado: str, precio_kg_str: str) -> int:
    if estado not in ("crudo", "limpio"):
        raise ReglaNegocioError("El estado del producto debe ser crudo o limpio.")
    precio_kg_c = pesos_a_centavos(precio_kg_str)
    if precio_kg_c < 0:
        raise ReglaNegocioError("El precio por kilogramo no puede ser negativo.")
    try:
        with transaccion_inmediata():
            return repo.crear_producto(tipo_id, talla_id, estado, precio_kg_c)
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError("Ese producto (tipo, talla y estado) ya existe en el catálogo.") from exc


def editar_precio_producto(producto_id: int, precio_kg_str: str) -> None:
    precio_kg_c = pesos_a_centavos(precio_kg_str)
    if precio_kg_c < 0:
        raise ReglaNegocioError("El precio por kilogramo no puede ser negativo.")
    with transaccion_inmediata():
        if repo.actualizar_precio_producto(producto_id, precio_kg_c) == 0:
            raise ReglaNegocioError("Producto no encontrado.")


def registrar_entrada_mercancia(
    producto_id: int,
    presentacion_id: int,
    bruto_kg_str: str,
    usuario_id: int,
    nota: str = "",
) -> int:
    producto = repo.obtener_producto(producto_id)
    if not producto:
        raise ReglaNegocioError("Selecciona un producto válido.")
    if producto["estado"] != "crudo":
        raise ReglaNegocioError("Las entradas de mercancía solo se registran en camarón crudo.")

    presentacion = repo.obtener_presentacion(presentacion_id)
    if not presentacion:
        raise ReglaNegocioError("Selecciona una presentación válida.")

    bruto_g = kg_a_gramos(bruto_kg_str)
    tara_g = presentacion["tara_g"]
    neto_g = calcular_peso_neto(bruto_g, tara_g)

    detalle_nota = nota.strip()
    prefijo = f"{presentacion['nombre']} (bruto {formatear_kg(bruto_g)} kg - tara {formatear_kg(tara_g)} kg)"
    nota_final = f"{prefijo} · {detalle_nota}" if detalle_nota else prefijo

    with transaccion_inmediata():
        repo.insertar_movimiento(
            producto_id=producto_id,
            tipo_mov="entrada",
            delta_g=neto_g,
            usuario_id=usuario_id,
            nota=nota_final,
        )
    return neto_g


def respaldar_base_datos(ruta_origen: str, carpeta_destino: str | None = None) -> str:
    destino_dir = carpeta_destino or os.path.join(
        os.path.dirname(os.path.abspath(ruta_origen)), "respaldos"
    )
    os.makedirs(destino_dir, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_respaldo = os.path.join(destino_dir, f"control_jeshua_{marca}.db")

    src = sqlite3.connect(ruta_origen)
    dst = sqlite3.connect(ruta_respaldo)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return ruta_respaldo
