from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import csv
import io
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


def kg_a_gramos(kg_str: str | float | Decimal, permitir_cero: bool = False) -> int:
    texto = str(kg_str).strip().replace(",", "")
    if not texto:
        if permitir_cero:
            return 0
        raise ReglaNegocioError("Captura un peso válido en kilogramos.")
    try:
        val = Decimal(texto)
    except (InvalidOperation, ValueError) as exc:
        raise ReglaNegocioError("Captura un peso válido en kilogramos.") from exc
    if not val.is_finite():
        raise ReglaNegocioError("Captura un peso válido en kilogramos.")
    exp = val.as_tuple().exponent
    if isinstance(exp, int) and exp < -3:
        raise ReglaNegocioError("El peso solo puede tener como máximo 3 decimales.")
    if permitir_cero:
        if val < 0:
            raise ReglaNegocioError("El peso no puede ser negativo.")
    else:
        if val <= 0:
            raise ReglaNegocioError("El peso debe ser mayor a cero.")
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


def formatear_envases(cantidad: int, presentacion: str) -> str:
    if not presentacion or presentacion == "Sin envase":
        return "Sin envase"
    nombre = presentacion.strip().lower()
    if cantidad == 1:
        return f"1 {nombre}"
    if nombre.endswith(("a", "e", "i", "o", "u")):
        plural = f"{nombre}s"
    else:
        plural = f"{nombre}es"
    return f"{cantidad} {plural}"


def _parsear_cantidad_envases(valor) -> int:
    try:
        texto = str(valor).strip()
        if not texto or "." in texto:
            raise ValueError
        cantidad = int(texto)
    except (TypeError, ValueError) as exc:
        raise ReglaNegocioError("La cantidad de envases debe ser un entero mayor a cero.") from exc
    if cantidad <= 0:
        raise ReglaNegocioError("La cantidad de envases debe ser mayor a cero.")
    return cantidad


def _parsear_lista_pesos(pesos_raw) -> list[int]:
    if isinstance(pesos_raw, str):
        partes = [p.strip() for p in pesos_raw.replace("\n", ",").replace(";", ",").split(",") if p.strip()]
    elif isinstance(pesos_raw, (list, tuple)):
        partes = [str(p).strip() for p in pesos_raw if str(p).strip()]
    else:
        partes = []
    if not partes:
        raise ReglaNegocioError("Captura al menos un peso en la lista.")
    return [kg_a_gramos(p) for p in partes]


def calcular_pesos_presentacion(
    presentacion,
    modo_peso: str = "",
    cantidad_envases=None,
    peso_envase_kg=None,
    pesos_uno=None,
    bruto_kg=None,
    tara_kg=None,
    incluye_envase: bool | None = None,
) -> dict:
    tara_unit_g = presentacion["tara_g"] if tara_kg in (None, "") else kg_a_gramos(tara_kg, permitir_cero=True)

    if modo_peso == "igual":
        cantidad = _parsear_cantidad_envases(cantidad_envases)
        peso_unit_g = kg_a_gramos(peso_envase_kg)
        usar_tara = bool(incluye_envase)
        bruto_total_g = cantidad * peso_unit_g
        tara_total_g = cantidad * tara_unit_g if usar_tara else 0
        neto_total_g = calcular_peso_neto(bruto_total_g, tara_total_g)
        neto_unit_g = peso_unit_g - (tara_unit_g if usar_tara else 0)
        aviso = verificar_peso_normal_presentacion(presentacion, neto_unit_g)
    elif modo_peso == "uno_por_uno":
        pesos_g = _parsear_lista_pesos(pesos_uno)
        if cantidad_envases not in (None, ""):
            cantidad_decl = _parsear_cantidad_envases(cantidad_envases)
            if cantidad_decl != len(pesos_g):
                raise ReglaNegocioError("La cantidad de envases no coincide con los pesos capturados.")
        cantidad = len(pesos_g)
        usar_tara = bool(incluye_envase)
        avisos = []
        for p_g in pesos_g:
            if usar_tara and tara_unit_g >= p_g:
                raise ReglaNegocioError("La tara debe ser menor que el peso de cada envase.")
            neto_i_g = p_g - (tara_unit_g if usar_tara else 0)
            av = verificar_peso_normal_presentacion(presentacion, neto_i_g)
            if av and av not in avisos:
                avisos.append(av)
        bruto_total_g = sum(pesos_g)
        tara_total_g = cantidad * tara_unit_g if usar_tara else 0
        neto_total_g = calcular_peso_neto(bruto_total_g, tara_total_g)
        aviso = avisos[0] if avisos else None
    else:
        cantidad = 1 if cantidad_envases in (None, "") else _parsear_cantidad_envases(cantidad_envases)
        usar_tara = bool(incluye_envase) if modo_peso == "directo" else True
        bruto_total_g = kg_a_gramos(bruto_kg)
        tara_total_g = cantidad * tara_unit_g if usar_tara else 0
        neto_total_g = calcular_peso_neto(bruto_total_g, tara_total_g)
        aviso = verificar_peso_normal_presentacion(presentacion, neto_total_g // cantidad)

    return {
        "cantidad_envases": cantidad,
        "bruto_g": bruto_total_g,
        "tara_g": tara_total_g,
        "neto_g": neto_total_g,
        "aviso": aviso,
    }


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


def verificar_peso_normal_presentacion(presentacion, neto_g: int) -> str | None:
    pmin = presentacion["peso_min_g"]
    pmax = presentacion["peso_max_g"]
    if pmax <= 0 and pmin <= 0:
        return None
    if neto_g < pmin or (pmax > 0 and neto_g > pmax):
        nombre = presentacion["nombre"].lower()
        if pmin == pmax:
            rango = f"{formatear_kg(pmin)} kg"
        else:
            rango = f"{formatear_kg(pmin)} a {formatear_kg(pmax)} kg"
        return f"Peso fuera de lo normal para un(a) {nombre} (normal: {rango}; capturado: {formatear_kg(neto_g)} kg)."
    return None


def crear_presentacion(
    nombre: str,
    tara_kg_str: str,
    peso_min_kg_str: str = "0",
    peso_max_kg_str: str = "0",
) -> int:
    limpio = nombre.strip()
    if not limpio:
        raise ReglaNegocioError("El nombre de la presentación es obligatorio.")
    tara_g = kg_a_gramos(tara_kg_str, permitir_cero=True)
    peso_min_g = kg_a_gramos(peso_min_kg_str or "0", permitir_cero=True)
    peso_max_g = kg_a_gramos(peso_max_kg_str or "0", permitir_cero=True)
    if peso_max_g > 0 and peso_min_g > peso_max_g:
        raise ReglaNegocioError("El peso normal mínimo no puede ser mayor al máximo.")
    try:
        with transaccion_inmediata():
            return repo.crear_presentacion(limpio, tara_g, peso_min_g, peso_max_g)
    except sqlite3.IntegrityError as exc:
        raise ReglaNegocioError(f"Ya existe la presentación '{limpio}'.") from exc


def editar_presentacion(
    presentacion_id: int,
    tara_kg_str: str,
    peso_min_kg_str: str | None = None,
    peso_max_kg_str: str | None = None,
) -> None:
    tara_g = kg_a_gramos(tara_kg_str, permitir_cero=True)
    peso_min_g = (
        kg_a_gramos(peso_min_kg_str or "0", permitir_cero=True)
        if peso_min_kg_str is not None
        else None
    )
    peso_max_g = (
        kg_a_gramos(peso_max_kg_str or "0", permitir_cero=True)
        if peso_max_kg_str is not None
        else None
    )
    if peso_min_g is not None and peso_max_g is not None and peso_max_g > 0 and peso_min_g > peso_max_g:
        raise ReglaNegocioError("El peso normal mínimo no puede ser mayor al máximo.")
    with transaccion_inmediata():
        if repo.actualizar_presentacion(presentacion_id, tara_g, peso_min_g, peso_max_g) == 0:
            raise ReglaNegocioError("Presentación no encontrada.")


def editar_tara_presentacion(presentacion_id: int, tara_kg_str: str) -> None:
    editar_presentacion(presentacion_id, tara_kg_str)


def crear_producto(tipo_id: int, talla_id: int, estado: str, precio_kg_str: str) -> int:
    if estado not in ("crudo", "cocido", "limpio"):
        raise ReglaNegocioError("El estado del producto debe ser crudo, cocido o limpio.")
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
    bruto_kg_str: str = "",
    usuario_id: int = 0,
    nota: str = "",
    modo_peso: str = "",
    cantidad_envases=None,
    peso_envase_kg=None,
    pesos_uno=None,
    incluye_envase: bool = False,
) -> dict:
    producto = repo.obtener_producto(producto_id)
    if not producto:
        raise ReglaNegocioError("Selecciona un producto válido.")
    if producto["estado"] != "crudo":
        raise ReglaNegocioError("Las entradas de mercancía solo se registran en camarón crudo.")

    presentacion = repo.obtener_presentacion(presentacion_id)
    if not presentacion:
        raise ReglaNegocioError("Selecciona una presentación válida.")

    calculo = calcular_pesos_presentacion(
        presentacion=presentacion,
        modo_peso=modo_peso,
        cantidad_envases=cantidad_envases,
        peso_envase_kg=peso_envase_kg,
        pesos_uno=pesos_uno,
        bruto_kg=bruto_kg_str,
        incluye_envase=incluye_envase,
    )
    neto_g = calculo["neto_g"]
    bruto_g = calculo["bruto_g"]
    tara_g = calculo["tara_g"]
    cantidad = calculo["cantidad_envases"]

    detalle_nota = nota.strip()
    etiqueta_env = formatear_envases(cantidad, presentacion["nombre"])
    prefijo = f"{etiqueta_env} (bruto {formatear_kg(bruto_g)} kg - tara {formatear_kg(tara_g)} kg)"
    nota_final = f"{prefijo} · {detalle_nota}" if detalle_nota else prefijo

    with transaccion_inmediata():
        repo.insertar_movimiento(
            producto_id=producto_id,
            tipo_mov="entrada",
            delta_g=neto_g,
            usuario_id=usuario_id,
            nota=nota_final,
            presentacion_id=presentacion_id,
            cantidad_envases=cantidad,
        )
    return {
        "neto_g": neto_g,
        "cantidad_envases": cantidad,
        "aviso": calculo["aviso"],
    }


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


def calcular_rendimiento_pct(entrada_g: int, salida_g: int) -> Decimal:
    if entrada_g <= 0:
        raise ReglaNegocioError("La entrada debe ser mayor a cero.")
    if salida_g <= 0:
        raise ReglaNegocioError("La salida debe ser mayor a cero.")
    if salida_g > entrada_g:
        raise ReglaNegocioError("La salida no puede ser mayor que la entrada.")
    return (Decimal(salida_g) * CIEN / Decimal(entrada_g)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def registrar_despique(
    producto_crudo_id: int,
    entrada_kg_str: str,
    usuario_id: int,
    producto_limpio_id: int | None = None,
    limpio_kg_str: str = "0",
    producto_cocido_id: int | None = None,
    cocido_kg_str: str = "0",
    nota: str = "",
) -> dict:
    entrada_g = kg_a_gramos(entrada_kg_str)
    limpio_g = kg_a_gramos(limpio_kg_str or "0", permitir_cero=True)
    cocido_g = kg_a_gramos(cocido_kg_str or "0", permitir_cero=True)

    salida_g = limpio_g + cocido_g
    if salida_g <= 0:
        raise ReglaNegocioError("Captura al menos un peso de salida (limpio o cocido) mayor a cero.")
    rendimiento_pct = calcular_rendimiento_pct(entrada_g, salida_g)
    merma_g = entrada_g - salida_g

    with transaccion_inmediata():
        crudo = repo.obtener_producto(producto_crudo_id)
        if not crudo or crudo["estado"] != "crudo":
            raise ReglaNegocioError("Selecciona un producto crudo válido.")

        limpio_id_final: int | None = None
        if limpio_g > 0:
            if not producto_limpio_id:
                raise ReglaNegocioError("Selecciona el producto limpio destino.")
            limpio = repo.obtener_producto(producto_limpio_id)
            if not limpio or limpio["estado"] != "limpio":
                raise ReglaNegocioError("Selecciona un producto limpio válido.")
            if crudo["tipo_id"] != limpio["tipo_id"]:
                raise ReglaNegocioError(
                    "El producto limpio debe ser del mismo tipo de camarón que el producto crudo."
                )
            limpio_id_final = limpio["id"]

        cocido_id_final: int | None = None
        if cocido_g > 0:
            if not producto_cocido_id:
                raise ReglaNegocioError("Selecciona el producto cocido destino.")
            cocido = repo.obtener_producto(producto_cocido_id)
            if not cocido or cocido["estado"] != "cocido":
                raise ReglaNegocioError("Selecciona un producto cocido válido.")
            if crudo["tipo_id"] != cocido["tipo_id"]:
                raise ReglaNegocioError(
                    "El producto cocido debe ser del mismo tipo de camarón que el producto crudo."
                )
            cocido_id_final = cocido["id"]

        existencia_crudo_g = repo.obtener_existencia_producto(producto_crudo_id)
        if entrada_g > existencia_crudo_g:
            raise ReglaNegocioError(
                f"Existencia insuficiente de crudo: hay {formatear_kg(existencia_crudo_g)} kg disponibles."
            )

        despique_id = repo.insertar_despique(
            producto_crudo_id=producto_crudo_id,
            producto_limpio_id=limpio_id_final,
            producto_cocido_id=cocido_id_final,
            entrada_g=entrada_g,
            limpio_g=limpio_g,
            cocido_g=cocido_g,
            salida_g=salida_g,
            merma_g=merma_g,
            nota=nota.strip(),
            usuario_id=usuario_id,
        )
        repo.insertar_movimiento(
            producto_id=producto_crudo_id,
            tipo_mov="despique_salida",
            delta_g=-entrada_g,
            referencia_id=despique_id,
            nota=f"Despique #{despique_id} (entrada crudo)",
            usuario_id=usuario_id,
        )
        if limpio_id_final and limpio_g > 0:
            repo.insertar_movimiento(
                producto_id=limpio_id_final,
                tipo_mov="despique_entrada",
                delta_g=limpio_g,
                referencia_id=despique_id,
                nota=f"Despique #{despique_id} (limpio · rendimiento {rendimiento_pct}%)",
                usuario_id=usuario_id,
            )
        if cocido_id_final and cocido_g > 0:
            repo.insertar_movimiento(
                producto_id=cocido_id_final,
                tipo_mov="despique_entrada",
                delta_g=cocido_g,
                referencia_id=despique_id,
                nota=f"Despique #{despique_id} (cocido · rendimiento {rendimiento_pct}%)",
                usuario_id=usuario_id,
            )

    return {
        "despique_id": despique_id,
        "entrada_g": entrada_g,
        "limpio_g": limpio_g,
        "cocido_g": cocido_g,
        "salida_g": salida_g,
        "merma_g": merma_g,
        "rendimiento_pct": rendimiento_pct,
    }


def obtener_datos_despique() -> dict:
    crudos = repo.listar_productos_con_existencia(estado="crudo")
    limpios = repo.listar_productos_con_existencia(estado="limpio")
    cocidos = repo.listar_productos_con_existencia(estado="cocido")

    historial = []
    for row in repo.listar_despiques():
        item = dict(row)
        item["rendimiento_pct"] = calcular_rendimiento_pct(item["entrada_g"], item["salida_g"])
        historial.append(item)

    promedios = []
    for row in repo.rendimiento_promedio_por_tipo():
        item = dict(row)
        if item["entrada_total_g"] > 0:
            item["rendimiento_pct"] = calcular_rendimiento_pct(
                item["entrada_total_g"], item["salida_total_g"]
            )
        else:
            item["rendimiento_pct"] = Decimal("0.00")
        promedios.append(item)

    return {
        "crudos": crudos,
        "limpios": limpios,
        "cocidos": cocidos,
        "historial": historial,
        "promedios": promedios,
    }


def calcular_importe_centavos(neto_g: int, precio_kg_c: int) -> int:
    if neto_g <= 0:
        raise ReglaNegocioError("El peso neto debe ser mayor a cero.")
    if precio_kg_c <= 0:
        raise ReglaNegocioError("El producto no tiene un precio válido configurado.")
    importe = (Decimal(neto_g) / MIL) * Decimal(precio_kg_c)
    return int(importe.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def registrar_venta(
    lineas: list[dict],
    tipo_pago: str,
    cliente_id: int | None,
    nuevo_cliente_nombre: str,
    usuario_id: int,
    nuevo_cliente_tel: str = "",
    nuevo_cliente_rfc: str = "",
    factura_nombre: str = "",
    factura_rfc: str = "",
) -> dict:
    if tipo_pago not in ("contado", "fiado"):
        raise ReglaNegocioError("Selecciona un tipo de pago válido (contado o fiado).")
    if not lineas:
        raise ReglaNegocioError("Agrega al menos un producto a la venta.")

    with transaccion_inmediata():
        cliente_final_id: int | None = None
        nombre_nuevo = nuevo_cliente_nombre.strip()
        if nombre_nuevo:
            try:
                cliente_final_id = repo.crear_cliente(
                    nombre_nuevo,
                    nuevo_cliente_tel.strip(),
                    nuevo_cliente_rfc.strip().upper(),
                )
            except sqlite3.IntegrityError as exc:
                raise ReglaNegocioError(f"Ya existe un cliente llamado '{nombre_nuevo}'.") from exc
        elif cliente_id:
            cli = repo.obtener_cliente(cliente_id)
            if not cli:
                raise ReglaNegocioError("El cliente seleccionado no existe.")
            cliente_final_id = cli["id"]

        if tipo_pago == "fiado" and cliente_final_id is None:
            raise ReglaNegocioError("Las ventas de fiado requieren seleccionar o crear un cliente.")

        detalles_preparados: list[dict] = []
        requerido_por_producto: dict[int, tuple[str, int]] = {}
        avisos: list[str] = []
        total_c = 0

        for linea in lineas:
            try:
                producto_id = int(linea["producto_id"])
                presentacion_id = int(linea["presentacion_id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ReglaNegocioError("Datos de producto o presentación inválidos en la venta.") from exc

            prod = repo.obtener_producto(producto_id)
            if not prod:
                raise ReglaNegocioError("Uno de los productos seleccionados no existe.")
            nombre_prod = f"{prod['tipo']} {prod['talla']} ({prod['estado']})"
            if prod["precio_kg_c"] <= 0:
                raise ReglaNegocioError(f"El producto {nombre_prod} no tiene precio por kg.")

            pres = repo.obtener_presentacion(presentacion_id)
            if not pres:
                raise ReglaNegocioError("Una de las presentaciones seleccionadas no existe.")

            calculo = calcular_pesos_presentacion(
                presentacion=pres,
                modo_peso=linea.get("modo_peso", ""),
                cantidad_envases=linea.get("cantidad_envases"),
                peso_envase_kg=linea.get("peso_envase_kg"),
                pesos_uno=linea.get("pesos_uno"),
                bruto_kg=linea.get("bruto_kg", ""),
                tara_kg=linea.get("tara_kg"),
                incluye_envase=bool(linea.get("incluye_envase", False)),
            )
            bruto_g = calculo["bruto_g"]
            tara_g = calculo["tara_g"]
            neto_g = calculo["neto_g"]
            cantidad_envases = calculo["cantidad_envases"]
            if calculo["aviso"]:
                avisos.append(calculo["aviso"])
            importe_c = calcular_importe_centavos(neto_g, prod["precio_kg_c"])

            prev_nombre, prev_g = requerido_por_producto.get(producto_id, (nombre_prod, 0))
            requerido_por_producto[producto_id] = (prev_nombre, prev_g + neto_g)
            total_c += importe_c

            detalles_preparados.append(
                {
                    "producto_id": producto_id,
                    "presentacion_id": presentacion_id,
                    "cantidad_envases": cantidad_envases,
                    "bruto_g": bruto_g,
                    "tara_g": tara_g,
                    "neto_g": neto_g,
                    "precio_kg_c": prod["precio_kg_c"],
                    "importe_c": importe_c,
                }
            )

        for pid, (nombre_prod, req_g) in requerido_por_producto.items():
            disponible_g = repo.obtener_existencia_producto(pid)
            if req_g > disponible_g:
                raise ReglaNegocioError(
                    f"Existencia insuficiente de {nombre_prod}: disponible {formatear_kg(disponible_g)} kg, solicitado {formatear_kg(req_g)} kg."
                )

        folio = repo.siguiente_folio_venta()
        venta_id = repo.insertar_venta(
            folio=folio,
            tipo_pago=tipo_pago,
            cliente_id=cliente_final_id,
            total_c=total_c,
            usuario_id=usuario_id,
            factura_nombre=factura_nombre.strip(),
            factura_rfc=factura_rfc.strip().upper(),
        )

        for d in detalles_preparados:
            repo.insertar_venta_detalle(
                venta_id=venta_id,
                producto_id=d["producto_id"],
                presentacion_id=d["presentacion_id"],
                bruto_g=d["bruto_g"],
                tara_g=d["tara_g"],
                neto_g=d["neto_g"],
                precio_kg_c=d["precio_kg_c"],
                importe_c=d["importe_c"],
                cantidad_envases=d["cantidad_envases"],
            )
            repo.insertar_movimiento(
                producto_id=d["producto_id"],
                tipo_mov="venta",
                delta_g=-d["neto_g"],
                referencia_id=venta_id,
                nota=f"Venta {folio}",
                usuario_id=usuario_id,
            )

    return {"venta_id": venta_id, "avisos": avisos}


def actualizar_datos_factura(venta_id: int, nombre: str, rfc: str) -> None:
    with transaccion_inmediata():
        if repo.actualizar_datos_factura(venta_id, nombre.strip(), rfc.strip().upper()) == 0:
            raise ReglaNegocioError("Venta no encontrada.")


def obtener_corte_dia(fecha_str: str = "") -> dict:
    fecha = fecha_str.strip() or date.today().isoformat()
    resumen = repo.obtener_corte_dia(fecha)
    desglose = repo.corte_por_tipo_y_talla(fecha)
    return {
        "fecha": fecha,
        "resumen": resumen,
        "desglose": desglose,
    }


def generar_csv_corte(fecha_str: str = "") -> tuple[str, str]:
    corte = obtener_corte_dia(fecha_str)
    r = corte["resumen"]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Control Jeshua - Corte del día", corte["fecha"]])
    writer.writerow([])
    writer.writerow(["Indicador", "Valor"])
    writer.writerow(["Número de ventas", r["num_ventas"]])
    writer.writerow(["Total vendido", formatear_pesos(r["total_vendido_c"])])
    writer.writerow(["Contado", formatear_pesos(r["contado_c"])])
    writer.writerow(["Fiado generado", formatear_pesos(r["fiado_generado_c"])])
    writer.writerow(["Abonos cobrados", formatear_pesos(r["abonos_cobrados_c"])])
    writer.writerow(["Kilos netos vendidos (kg)", formatear_kg(r["kg_netos_g"])])
    writer.writerow(["Merma del día (kg)", formatear_kg(r["merma_dia_g"])])
    writer.writerow([])
    writer.writerow(["Tipo", "Talla", "Estado", "Kg netos", "Importe"])
    for d in corte["desglose"]:
        writer.writerow([
            d["tipo"],
            d["talla"],
            d["estado"].capitalize(),
            formatear_kg(d["kg_netos_g"]),
            formatear_pesos(d["importe_c"]),
        ])
    contenido = "\ufeff" + buf.getvalue()
    return f"corte_jeshua_{corte['fecha']}.csv", contenido


def listar_clientes_fiado() -> list[dict]:
    clientes = []
    for row in repo.listar_clientes_con_saldo():
        item = dict(row)
        item["saldo_c"] = item["total_fiado_c"] - item["total_abonado_c"]
        if item["total_fiado_c"] > 0 or item["saldo_c"] > 0:
            clientes.append(item)
    return clientes


def obtener_detalle_fiado_cliente(cliente_id: int):
    cliente = repo.obtener_cliente(cliente_id)
    if not cliente:
        return None
    ventas = []
    saldo_total_c = 0
    for row in repo.listar_ventas_fiado_cliente(cliente_id):
        v = dict(row)
        v["saldo_c"] = v["total_c"] - v["abonado_c"]
        saldo_total_c += v["saldo_c"]
        ventas.append(v)
    abonos = repo.listar_abonos_cliente(cliente_id)
    return {
        "cliente": cliente,
        "ventas": ventas,
        "abonos": abonos,
        "saldo_total_c": saldo_total_c,
    }


def registrar_abono(venta_id: int, monto_pesos_str: str, usuario_id: int, nota: str = "") -> dict:
    monto_c = pesos_a_centavos(monto_pesos_str)
    if monto_c <= 0:
        raise ReglaNegocioError("El monto del abono debe ser mayor a cero.")

    with transaccion_inmediata():
        venta = repo.obtener_venta_fiado(venta_id)
        if not venta or venta["tipo_pago"] != "fiado" or venta["cliente_id"] is None:
            raise ReglaNegocioError("Venta de fiado no encontrada.")
        saldo_actual_c = venta["total_c"] - venta["abonado_c"]
        if saldo_actual_c <= 0:
            raise ReglaNegocioError("Esta venta ya se encuentra liquidada.")
        if monto_c > saldo_actual_c:
            raise ReglaNegocioError(
                f"El abono ({formatear_pesos(monto_c)}) supera el saldo pendiente ({formatear_pesos(saldo_actual_c)})."
            )
        repo.insertar_abono(
            venta_id=venta_id,
            cliente_id=venta["cliente_id"],
            monto_c=monto_c,
            nota=nota.strip(),
            usuario_id=usuario_id,
        )

    return {
        "cliente_id": venta["cliente_id"],
        "folio": venta["folio"],
        "monto_c": monto_c,
        "nuevo_saldo_c": saldo_actual_c - monto_c,
    }


def registrar_ajuste_inventario(
    producto_id: int,
    conteo_kg_str: str,
    nota: str,
    usuario_id: int,
) -> int:
    nota_limpia = nota.strip()
    if not nota_limpia:
        raise ReglaNegocioError("La nota o motivo del ajuste es obligatoria.")
    conteo_g = kg_a_gramos(conteo_kg_str, permitir_cero=True)
    if conteo_g < 0:
        raise ReglaNegocioError("El conteo físico no puede ser negativo.")

    with transaccion_inmediata():
        prod = repo.obtener_producto(producto_id)
        if not prod:
            raise ReglaNegocioError("Selecciona un producto válido.")
        actual_g = repo.obtener_existencia_producto(producto_id)
        delta_g = conteo_g - actual_g
        if delta_g == 0:
            raise ReglaNegocioError("El conteo físico coincide con la existencia actual; no hay diferencia que ajustar.")
        repo.insertar_movimiento(
            producto_id=producto_id,
            tipo_mov="ajuste",
            delta_g=delta_g,
            usuario_id=usuario_id,
            nota=f"Conteo físico ({formatear_kg(actual_g)} -> {formatear_kg(conteo_g)} kg): {nota_limpia}",
        )
    return delta_g
