from app.db import get_db


def obtener_usuario_por_username(username: str):
    return get_db().execute(
        "SELECT * FROM usuarios WHERE username = ? AND activo = 1",
        (username,),
    ).fetchone()


def obtener_usuario_por_id(usuario_id: int):
    return get_db().execute(
        "SELECT * FROM usuarios WHERE id = ? AND activo = 1",
        (usuario_id,),
    ).fetchone()


def resumen_panel_hoy():
    db = get_db()
    existencia_total_g = db.execute(
        "SELECT COALESCE(SUM(delta_g), 0) AS total FROM movimientos"
    ).fetchone()["total"]

    ventas_hoy_c = db.execute(
        """
        SELECT COALESCE(SUM(total_c), 0) AS total
        FROM ventas
        WHERE date(creado_en) = date('now', 'localtime')
        """
    ).fetchone()["total"]

    merma_hoy_g = db.execute(
        """
        SELECT COALESCE(SUM(merma_g), 0) AS total
        FROM despiques
        WHERE date(creado_en) = date('now', 'localtime')
        """
    ).fetchone()["total"]

    fiado_pendiente_c = db.execute(
        """
        SELECT COALESCE(SUM(
            v.total_c - COALESCE((SELECT SUM(a.monto_c) FROM abonos a WHERE a.venta_id = v.id), 0)
        ), 0) AS pendiente
        FROM ventas v
        WHERE v.tipo_pago = 'fiado'
        """
    ).fetchone()["pendiente"]

    return {
        "existencia_total_g": existencia_total_g,
        "ventas_hoy_c": ventas_hoy_c,
        "merma_hoy_g": merma_hoy_g,
        "fiado_pendiente_c": fiado_pendiente_c,
    }


def listar_existencias(buscar: str = "", estado: str = "", solo_bajas: bool = False):
    sql = """
        SELECT
            p.id,
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            p.precio_kg_c,
            p.stock_minimo_g,
            COALESCE(SUM(m.delta_g), 0) AS existencia_g
        FROM productos p
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        LEFT JOIN movimientos m ON m.producto_id = p.id
        WHERE p.activo = 1
    """
    params: list = []
    if estado in ("crudo", "limpio"):
        sql += " AND p.estado = ?"
        params.append(estado)
    if buscar:
        like = f"%{buscar.strip()}%"
        sql += " AND (t.nombre LIKE ? OR ta.nombre LIKE ? OR p.estado LIKE ?)"
        params.extend([like, like, like])

    sql += """
        GROUP BY p.id, t.nombre, ta.nombre, p.estado, p.precio_kg_c, p.stock_minimo_g
    """
    if solo_bajas:
        sql += " HAVING COALESCE(SUM(m.delta_g), 0) <= p.stock_minimo_g"

    sql += " ORDER BY t.nombre, ta.orden, p.estado"
    return get_db().execute(sql, params).fetchall()


def ventas_por_tipo_hoy():
    return get_db().execute(
        """
        SELECT
            t.nombre AS tipo,
            COALESCE(SUM(CASE WHEN date(v.creado_en) = date('now', 'localtime') THEN vd.importe_c ELSE 0 END), 0) AS importe_c,
            COALESCE(SUM(CASE WHEN date(v.creado_en) = date('now', 'localtime') THEN vd.neto_g ELSE 0 END), 0) AS neto_g
        FROM tipos t
        LEFT JOIN productos p ON p.tipo_id = t.id
        LEFT JOIN venta_detalle vd ON vd.producto_id = p.id
        LEFT JOIN ventas v ON v.id = vd.venta_id
        WHERE t.activo = 1
        GROUP BY t.id, t.nombre
        ORDER BY t.id
        """
    ).fetchall()
