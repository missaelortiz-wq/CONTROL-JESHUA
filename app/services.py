from decimal import Decimal, ROUND_HALF_UP
from werkzeug.security import check_password_hash
from app import repositories as repo

MIL = Decimal("1000")
CIEN = Decimal("100")


def kg_a_gramos(kg_str: str | float | Decimal) -> int:
    val = Decimal(str(kg_str).strip().replace(",", "."))
    return int((val * MIL).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pesos_a_centavos(pesos_str: str | float | Decimal) -> int:
    val = Decimal(str(pesos_str).strip().replace(",", ""))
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


def obtener_datos_panel(buscar: str = "", estado: str = "", solo_bajas: bool = False):
    resumen = repo.resumen_panel_hoy()
    existencias_raw = repo.listar_existencias(buscar=buscar, estado=estado, solo_bajas=solo_bajas)
    existencias = []
    for row in existencias_raw:
        item = dict(row)
        eg = item["existencia_g"]
        min_g = item["stock_minimo_g"]
        if eg <= 0:
            item["nivel_stock"] = "agotado"
            item["nivel_texto"] = "Agotado"
        elif eg <= min_g:
            item["nivel_stock"] = "bajo"
            item["nivel_texto"] = "Existencia baja"
        else:
            item["nivel_stock"] = "normal"
            item["nivel_texto"] = "Normal"
        existencias.append(item)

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
