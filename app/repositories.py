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
    if estado in ("crudo", "cocido", "limpio"):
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
        sql += " HAVING COALESCE(SUM(m.delta_g), 0) < 5000"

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


def listar_tipos():
    return get_db().execute(
        "SELECT id, nombre, activo FROM tipos WHERE activo = 1 ORDER BY nombre"
    ).fetchall()


def crear_tipo(nombre: str) -> int:
    cur = get_db().execute("INSERT INTO tipos (nombre) VALUES (?)", (nombre,))
    return cur.lastrowid


def renombrar_tipo(tipo_id: int, nuevo_nombre: str) -> int:
    cur = get_db().execute(
        "UPDATE tipos SET nombre = ? WHERE id = ? AND activo = 1",
        (nuevo_nombre, tipo_id),
    )
    return cur.rowcount


def listar_tallas():
    return get_db().execute(
        "SELECT id, nombre, orden, activo FROM tallas WHERE activo = 1 ORDER BY orden, nombre"
    ).fetchall()


def crear_talla(nombre: str, orden: int) -> int:
    cur = get_db().execute(
        "INSERT INTO tallas (nombre, orden) VALUES (?, ?)",
        (nombre, orden),
    )
    return cur.lastrowid


def listar_presentaciones():
    return get_db().execute(
        """
        SELECT id, nombre, tara_g, peso_min_g, peso_max_g, activo
        FROM presentaciones
        WHERE activo = 1
        ORDER BY tara_g DESC, nombre
        """
    ).fetchall()


def obtener_presentacion(presentacion_id: int):
    return get_db().execute(
        """
        SELECT id, nombre, tara_g, peso_min_g, peso_max_g
        FROM presentaciones
        WHERE id = ? AND activo = 1
        """,
        (presentacion_id,),
    ).fetchone()


def crear_presentacion(nombre: str, tara_g: int, peso_min_g: int = 0, peso_max_g: int = 0) -> int:
    cur = get_db().execute(
        """
        INSERT INTO presentaciones (nombre, tara_g, peso_min_g, peso_max_g)
        VALUES (?, ?, ?, ?)
        """,
        (nombre, tara_g, peso_min_g, peso_max_g),
    )
    return cur.lastrowid


def actualizar_presentacion(
    presentacion_id: int,
    tara_g: int,
    peso_min_g: int | None = None,
    peso_max_g: int | None = None,
) -> int:
    if peso_min_g is None or peso_max_g is None:
        cur = get_db().execute(
            "UPDATE presentaciones SET tara_g = ? WHERE id = ? AND activo = 1",
            (tara_g, presentacion_id),
        )
    else:
        cur = get_db().execute(
            """
            UPDATE presentaciones
            SET tara_g = ?, peso_min_g = ?, peso_max_g = ?
            WHERE id = ? AND activo = 1
            """,
            (tara_g, peso_min_g, peso_max_g, presentacion_id),
        )
    return cur.rowcount


def listar_productos(estado: str = ""):
    sql = """
        SELECT
            p.id,
            p.tipo_id,
            p.talla_id,
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            p.precio_kg_c,
            p.stock_minimo_g
        FROM productos p
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        WHERE p.activo = 1
    """
    params: list = []
    if estado in ("crudo", "cocido", "limpio"):
        sql += " AND p.estado = ?"
        params.append(estado)
    sql += " ORDER BY t.nombre, ta.orden, p.estado"
    return get_db().execute(sql, params).fetchall()


def obtener_producto(producto_id: int):
    return get_db().execute(
        """
        SELECT p.*, t.nombre AS tipo, ta.nombre AS talla
        FROM productos p
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        WHERE p.id = ? AND p.activo = 1
        """,
        (producto_id,),
    ).fetchone()


def crear_producto(tipo_id: int, talla_id: int, estado: str, precio_kg_c: int) -> int:
    cur = get_db().execute(
        """
        INSERT INTO productos (tipo_id, talla_id, estado, precio_kg_c, stock_minimo_g)
        VALUES (?, ?, ?, ?, 5000)
        """,
        (tipo_id, talla_id, estado, precio_kg_c),
    )
    return cur.lastrowid


def actualizar_precio_producto(producto_id: int, precio_kg_c: int) -> int:
    cur = get_db().execute(
        "UPDATE productos SET precio_kg_c = ? WHERE id = ? AND activo = 1",
        (precio_kg_c, producto_id),
    )
    return cur.rowcount


def insertar_movimiento(
    producto_id: int,
    tipo_mov: str,
    delta_g: int,
    usuario_id: int,
    nota: str = "",
    referencia_id: int | None = None,
    presentacion_id: int | None = None,
    cantidad_envases: int = 1,
) -> int:
    cur = get_db().execute(
        """
        INSERT INTO movimientos (
            producto_id, tipo_mov, delta_g, presentacion_id, cantidad_envases, referencia_id, nota, usuario_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (producto_id, tipo_mov, delta_g, presentacion_id, cantidad_envases, referencia_id, nota, usuario_id),
    )
    return cur.lastrowid


def listar_entradas_recientes(limite: int = 25):
    return get_db().execute(
        """
        SELECT
            m.id,
            m.delta_g,
            m.cantidad_envases,
            m.nota,
            m.creado_en,
            t.nombre AS tipo,
            ta.nombre AS talla,
            COALESCE(pr.nombre, '') AS presentacion,
            u.nombre AS usuario
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        LEFT JOIN presentaciones pr ON pr.id = m.presentacion_id
        JOIN usuarios u ON u.id = m.usuario_id
        WHERE m.tipo_mov = 'entrada'
        ORDER BY m.id DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()


def obtener_existencia_producto(producto_id: int) -> int:
    return get_db().execute(
        "SELECT COALESCE(SUM(delta_g), 0) AS existencia_g FROM movimientos WHERE producto_id = ?",
        (producto_id,),
    ).fetchone()["existencia_g"]


def listar_productos_con_existencia(estado: str = ""):
    sql = """
        SELECT
            p.id,
            p.tipo_id,
            p.talla_id,
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            p.precio_kg_c,
            COALESCE(SUM(m.delta_g), 0) AS existencia_g
        FROM productos p
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        LEFT JOIN movimientos m ON m.producto_id = p.id
        WHERE p.activo = 1
    """
    params: list = []
    if estado in ("crudo", "cocido", "limpio"):
        sql += " AND p.estado = ?"
        params.append(estado)
    sql += " GROUP BY p.id, p.tipo_id, p.talla_id, t.nombre, ta.nombre, p.estado, p.precio_kg_c"
    sql += " ORDER BY t.nombre, ta.orden, p.estado"
    return get_db().execute(sql, params).fetchall()


def insertar_despique(
    producto_crudo_id: int,
    producto_limpio_id: int | None,
    producto_cocido_id: int | None,
    entrada_g: int,
    limpio_g: int,
    cocido_g: int,
    salida_g: int,
    merma_g: int,
    nota: str,
    usuario_id: int,
) -> int:
    cur = get_db().execute(
        """
        INSERT INTO despiques (
            producto_crudo_id, producto_limpio_id, producto_cocido_id,
            entrada_g, limpio_g, cocido_g, salida_g, merma_g, nota, usuario_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            producto_crudo_id,
            producto_limpio_id,
            producto_cocido_id,
            entrada_g,
            limpio_g,
            cocido_g,
            salida_g,
            merma_g,
            nota,
            usuario_id,
        ),
    )
    return cur.lastrowid


def listar_despiques(limite: int = 50):
    return get_db().execute(
        """
        SELECT
            d.id,
            d.entrada_g,
            d.limpio_g,
            d.cocido_g,
            d.salida_g,
            d.merma_g,
            d.nota,
            d.creado_en,
            tc.nombre AS tipo,
            tac.nombre AS talla_crudo,
            tal.nombre AS talla_limpio,
            tacoc.nombre AS talla_cocido,
            u.nombre AS usuario
        FROM despiques d
        JOIN productos pc ON pc.id = d.producto_crudo_id
        LEFT JOIN productos pl ON pl.id = d.producto_limpio_id
        LEFT JOIN productos pcoc ON pcoc.id = d.producto_cocido_id
        JOIN tipos tc ON tc.id = pc.tipo_id
        JOIN tallas tac ON tac.id = pc.talla_id
        LEFT JOIN tallas tal ON tal.id = pl.talla_id
        LEFT JOIN tallas tacoc ON tacoc.id = pcoc.talla_id
        JOIN usuarios u ON u.id = d.usuario_id
        ORDER BY d.id DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()


def rendimiento_promedio_por_tipo():
    return get_db().execute(
        """
        SELECT
            t.nombre AS tipo,
            COUNT(d.id) AS total_despiques,
            COALESCE(SUM(d.entrada_g), 0) AS entrada_total_g,
            COALESCE(SUM(d.salida_g), 0) AS salida_total_g,
            COALESCE(SUM(d.merma_g), 0) AS merma_total_g
        FROM tipos t
        LEFT JOIN productos pc ON pc.tipo_id = t.id AND pc.estado = 'crudo'
        LEFT JOIN despiques d ON d.producto_crudo_id = pc.id
        WHERE t.activo = 1
        GROUP BY t.id, t.nombre
        ORDER BY t.nombre
        """
    ).fetchall()


def listar_clientes():
    return get_db().execute(
        "SELECT id, nombre, telefono, rfc, notas FROM clientes WHERE activo = 1 ORDER BY nombre"
    ).fetchall()


def obtener_cliente(cliente_id: int):
    return get_db().execute(
        "SELECT id, nombre, telefono, rfc, notas FROM clientes WHERE id = ? AND activo = 1",
        (cliente_id,),
    ).fetchone()


def crear_cliente(nombre: str, telefono: str = "", rfc: str = "", notas: str = "") -> int:
    cur = get_db().execute(
        "INSERT INTO clientes (nombre, telefono, rfc, notas) VALUES (?, ?, ?, ?)",
        (nombre, telefono, rfc, notas),
    )
    return cur.lastrowid


def siguiente_folio_venta() -> str:
    siguiente = get_db().execute(
        "SELECT COALESCE(MAX(id), 0) + 1 AS sig FROM ventas"
    ).fetchone()["sig"]
    return f"V-{siguiente:05d}"


def insertar_venta(
    folio: str,
    tipo_pago: str,
    cliente_id: int | None,
    total_c: int,
    usuario_id: int,
    factura_nombre: str = "",
    factura_rfc: str = "",
) -> int:
    cur = get_db().execute(
        """
        INSERT INTO ventas (folio, tipo_pago, cliente_id, factura_nombre, factura_rfc, total_c, usuario_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (folio, tipo_pago, cliente_id, factura_nombre, factura_rfc, total_c, usuario_id),
    )
    return cur.lastrowid


def actualizar_datos_factura(venta_id: int, factura_nombre: str, factura_rfc: str) -> int:
    cur = get_db().execute(
        "UPDATE ventas SET factura_nombre = ?, factura_rfc = ? WHERE id = ?",
        (factura_nombre, factura_rfc, venta_id),
    )
    return cur.rowcount


def insertar_venta_detalle(
    venta_id: int,
    producto_id: int,
    presentacion_id: int,
    bruto_g: int,
    tara_g: int,
    neto_g: int,
    precio_kg_c: int,
    importe_c: int,
    cantidad_envases: int = 1,
) -> int:
    cur = get_db().execute(
        """
        INSERT INTO venta_detalle (
            venta_id, producto_id, presentacion_id, cantidad_envases, bruto_g, tara_g, neto_g, precio_kg_c, importe_c
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            venta_id,
            producto_id,
            presentacion_id,
            cantidad_envases,
            bruto_g,
            tara_g,
            neto_g,
            precio_kg_c,
            importe_c,
        ),
    )
    return cur.lastrowid


def listar_ventas(fecha: str = "", tipo_pago: str = ""):
    sql = """
        SELECT
            v.id,
            v.folio,
            v.tipo_pago,
            v.total_c,
            v.creado_en,
            COALESCE(c.nombre, 'Público general') AS cliente,
            u.nombre AS usuario,
            COALESCE(SUM(vd.neto_g), 0) AS neto_total_g,
            COALESCE(GROUP_CONCAT(
                CASE
                    WHEN pr.nombre = 'Sin envase' THEN 'Sin envase'
                    ELSE vd.cantidad_envases || ' ' || lower(pr.nombre) ||
                        CASE WHEN vd.cantidad_envases = 1 THEN ''
                             WHEN lower(pr.nombre) = 'costal' THEN 'es'
                             ELSE 's' END
                END, ', '
            ), '') AS resumen_envases
        FROM ventas v
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN clientes c ON c.id = v.cliente_id
        LEFT JOIN venta_detalle vd ON vd.venta_id = v.id
        LEFT JOIN presentaciones pr ON pr.id = vd.presentacion_id
        WHERE 1 = 1
    """
    params: list = []
    if fecha:
        sql += " AND date(v.creado_en) = ?"
        params.append(fecha)
    if tipo_pago in ("contado", "fiado"):
        sql += " AND v.tipo_pago = ?"
        params.append(tipo_pago)
    sql += """
        GROUP BY v.id, v.folio, v.tipo_pago, v.total_c, v.creado_en, c.nombre, u.nombre
        ORDER BY v.id DESC
    """
    return get_db().execute(sql, params).fetchall()


def obtener_venta_con_detalle(venta_id: int):
    db = get_db()
    venta = db.execute(
        """
        SELECT
            v.*,
            COALESCE(NULLIF(v.factura_nombre, ''), c.nombre, 'Público general') AS cliente_nombre,
            COALESCE(c.telefono, '') AS cliente_telefono,
            COALESCE(NULLIF(v.factura_rfc, ''), c.rfc, '') AS cliente_rfc,
            u.nombre AS usuario_nombre
        FROM ventas v
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN clientes c ON c.id = v.cliente_id
        WHERE v.id = ?
        """,
        (venta_id,),
    ).fetchone()
    if not venta:
        return None, []
    detalles = db.execute(
        """
        SELECT
            vd.*,
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            pr.nombre AS presentacion
        FROM venta_detalle vd
        JOIN productos p ON p.id = vd.producto_id
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        JOIN presentaciones pr ON pr.id = vd.presentacion_id
        WHERE vd.venta_id = ?
        ORDER BY vd.id
        """,
        (venta_id,),
    ).fetchall()
    return venta, detalles


def obtener_corte_dia(fecha: str) -> dict:
    db = get_db()
    ventas_row = db.execute(
        """
        SELECT
            COUNT(*) AS num_ventas,
            COALESCE(SUM(total_c), 0) AS total_vendido_c,
            COALESCE(SUM(CASE WHEN tipo_pago = 'contado' THEN total_c ELSE 0 END), 0) AS contado_c,
            COALESCE(SUM(CASE WHEN tipo_pago = 'fiado' THEN total_c ELSE 0 END), 0) AS fiado_generado_c
        FROM ventas
        WHERE date(creado_en) = ?
        """,
        (fecha,),
    ).fetchone()

    kg_netos_g = db.execute(
        """
        SELECT COALESCE(SUM(vd.neto_g), 0) AS total_g
        FROM venta_detalle vd
        JOIN ventas v ON v.id = vd.venta_id
        WHERE date(v.creado_en) = ?
        """,
        (fecha,),
    ).fetchone()["total_g"]

    abonos_cobrados_c = db.execute(
        """
        SELECT COALESCE(SUM(monto_c), 0) AS total_c
        FROM abonos
        WHERE date(creado_en) = ?
        """,
        (fecha,),
    ).fetchone()["total_c"]

    merma_dia_g = db.execute(
        """
        SELECT COALESCE(SUM(merma_g), 0) AS total_g
        FROM despiques
        WHERE date(creado_en) = ?
        """,
        (fecha,),
    ).fetchone()["total_g"]

    return {
        "fecha": fecha,
        "num_ventas": ventas_row["num_ventas"],
        "total_vendido_c": ventas_row["total_vendido_c"],
        "contado_c": ventas_row["contado_c"],
        "fiado_generado_c": ventas_row["fiado_generado_c"],
        "abonos_cobrados_c": abonos_cobrados_c,
        "kg_netos_g": kg_netos_g,
        "merma_dia_g": merma_dia_g,
    }


def corte_por_tipo_y_talla(fecha: str):
    return get_db().execute(
        """
        SELECT
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            COALESCE(SUM(vd.neto_g), 0) AS kg_netos_g,
            COALESCE(SUM(vd.importe_c), 0) AS importe_c
        FROM venta_detalle vd
        JOIN ventas v ON v.id = vd.venta_id
        JOIN productos p ON p.id = vd.producto_id
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        WHERE date(v.creado_en) = ?
        GROUP BY t.nombre, ta.nombre, ta.orden, p.estado
        ORDER BY t.nombre, ta.orden, p.estado
        """,
        (fecha,),
    ).fetchall()


def listar_clientes_con_saldo():
    return get_db().execute(
        """
        SELECT
            c.id,
            c.nombre,
            c.telefono,
            COALESCE((
                SELECT SUM(v.total_c) FROM ventas v
                WHERE v.cliente_id = c.id AND v.tipo_pago = 'fiado'
            ), 0) AS total_fiado_c,
            COALESCE((
                SELECT SUM(a.monto_c) FROM abonos a
                WHERE a.cliente_id = c.id
            ), 0) AS total_abonado_c
        FROM clientes c
        WHERE c.activo = 1
        ORDER BY c.nombre
        """
    ).fetchall()


def listar_ventas_fiado_cliente(cliente_id: int):
    return get_db().execute(
        """
        SELECT
            v.id,
            v.folio,
            v.total_c,
            v.creado_en,
            COALESCE((SELECT SUM(a.monto_c) FROM abonos a WHERE a.venta_id = v.id), 0) AS abonado_c
        FROM ventas v
        WHERE v.cliente_id = ? AND v.tipo_pago = 'fiado'
        ORDER BY v.id DESC
        """,
        (cliente_id,),
    ).fetchall()


def listar_abonos_cliente(cliente_id: int):
    return get_db().execute(
        """
        SELECT
            a.id,
            a.monto_c,
            a.nota,
            a.creado_en,
            v.folio,
            u.nombre AS usuario
        FROM abonos a
        JOIN ventas v ON v.id = a.venta_id
        JOIN usuarios u ON u.id = a.usuario_id
        WHERE a.cliente_id = ?
        ORDER BY a.id DESC
        """,
        (cliente_id,),
    ).fetchall()


def obtener_venta_fiado(venta_id: int):
    return get_db().execute(
        """
        SELECT
            v.id,
            v.folio,
            v.cliente_id,
            v.tipo_pago,
            v.total_c,
            COALESCE((SELECT SUM(a.monto_c) FROM abonos a WHERE a.venta_id = v.id), 0) AS abonado_c
        FROM ventas v
        WHERE v.id = ?
        """,
        (venta_id,),
    ).fetchone()


def insertar_abono(venta_id: int, cliente_id: int, monto_c: int, nota: str, usuario_id: int) -> int:
    cur = get_db().execute(
        """
        INSERT INTO abonos (venta_id, cliente_id, monto_c, nota, usuario_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (venta_id, cliente_id, monto_c, nota, usuario_id),
    )
    return cur.lastrowid


def listar_ajustes_recientes(limite: int = 30):
    return get_db().execute(
        """
        SELECT
            m.id,
            m.delta_g,
            m.nota,
            m.creado_en,
            t.nombre AS tipo,
            ta.nombre AS talla,
            p.estado,
            u.nombre AS usuario
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        JOIN tipos t ON t.id = p.tipo_id
        JOIN tallas ta ON ta.id = p.talla_id
        JOIN usuarios u ON u.id = m.usuario_id
        WHERE m.tipo_mov = 'ajuste'
        ORDER BY m.id DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()
