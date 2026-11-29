"""
Lógica de Negocio y Servicios de Inventario.
Maneja consultas, altas, traspasos y la regla de descuento al comprar.
"""

from database import get_connection

def get_inventory_summary(warehouse_id=None, search=None, category=None):
    """
    Retorna el inventario consolidado o filtrado por almacén.
    Incluye desglose de Almacén 1, 2, 3 y total general.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT 
        p.id,
        p.barcode,
        p.name,
        p.category,
        p.price,
        p.cost,
        p.image_url,
        p.description,
        p.min_stock,
        COALESCE(SUM(CASE WHEN ws.warehouse_id = 1 THEN ws.quantity ELSE 0 END), 0) AS stock_alm_1,
        COALESCE(SUM(CASE WHEN ws.warehouse_id = 2 THEN ws.quantity ELSE 0 END), 0) AS stock_alm_2,
        COALESCE(SUM(CASE WHEN ws.warehouse_id = 3 THEN ws.quantity ELSE 0 END), 0) AS stock_alm_3,
        COALESCE(SUM(ws.quantity), 0) AS total_stock
    FROM products p
    LEFT JOIN warehouse_stock ws ON p.id = ws.product_id
    WHERE 1=1
    """
    params = []

    if search:
        query += " AND (p.barcode LIKE ? OR p.name LIKE ? OR p.description LIKE ?)"
        s = f"%{search}%"
        params.extend([s, s, s])

    if category and category != "all":
        query += " AND p.category = ?"
        params.append(category)

    query += " GROUP BY p.id ORDER BY p.name ASC"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    items = []
    for r in rows:
        item = dict(r)
        # Si se especificó un almacén concreto para vista de almacén
        if warehouse_id:
            w_id = int(warehouse_id)
            if w_id == 1:
                item["warehouse_stock"] = item["stock_alm_1"]
            elif w_id == 2:
                item["warehouse_stock"] = item["stock_alm_2"]
            elif w_id == 3:
                item["warehouse_stock"] = item["stock_alm_3"]
            else:
                item["warehouse_stock"] = item["total_stock"]
        items.append(item)

    return items

def get_client_catalog(search=None, category=None):
    """
    Catálogo exclusivo para clientes.
    Solo expone el stock general disponible (sin revelar datos de bodega).
    """
    items = get_inventory_summary(search=search, category=category)
    catalog = []
    for item in items:
        catalog.append({
            "id": item["id"],
            "barcode": item["barcode"],
            "name": item["name"],
            "category": item["category"],
            "price": item["price"],
            "image_url": item["image_url"],
            "description": item["description"],
            "total_stock": item["total_stock"],
            "available": item["total_stock"] > 0
        })
    return catalog

def get_categories():
    """Retorna lista única de categorías registradas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT category FROM products ORDER BY category ASC")
    cats = [row[0] for row in cursor.fetchall() if row[0]]
    conn.close()
    return cats

def find_product_by_barcode(barcode):
    """Busca un producto por código de barras."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE barcode = ?", (barcode.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def register_stock_in(data):
    """
    Registra alta/entrada de mercancía en bodega.
    Soporta crear producto nuevo o añadir stock a uno existente.
    """
    barcode = str(data.get("barcode", "")).strip()
    warehouse_id = int(data.get("warehouse_id", 1))
    quantity = int(data.get("quantity", 0))

    if not barcode:
        raise ValueError("El código de barras es obligatorio.")
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor a 0.")
    if warehouse_id not in (1, 2, 3):
        raise ValueError("Almacén inválido (debe ser 1, 2 o 3).")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Verificar si el producto ya existe
        cursor.execute("SELECT id, name FROM products WHERE barcode = ?", (barcode,))
        prod = cursor.fetchone()

        if prod:
            product_id = prod["id"]
            prod_name = prod["name"]
            # Si enviaron nuevos precios o datos, opcionalmente actualizar
            if data.get("price"):
                cursor.execute("""
                UPDATE products 
                SET price = ?, cost = COALESCE(?, cost), name = COALESCE(?, name), category = COALESCE(?, category)
                WHERE id = ?
                """, (float(data["price"]), data.get("cost"), data.get("name"), data.get("category"), product_id))
        else:
            # Nuevo producto
            name = data.get("name", "").strip() or f"Producto {barcode}"
            category = data.get("category", "General").strip()
            price = float(data.get("price", 0.0))
            cost = float(data.get("cost", 0.0))
            image_url = data.get("image_url", "").strip()
            description = data.get("description", "").strip()

            cursor.execute("""
            INSERT INTO products (barcode, name, category, price, cost, image_url, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (barcode, name, category, price, cost, image_url, description))
            product_id = cursor.lastrowid
            prod_name = name

        # Aumentar stock en el almacén seleccionado
        cursor.execute("""
        INSERT INTO warehouse_stock (warehouse_id, product_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(warehouse_id, product_id) 
        DO UPDATE SET quantity = quantity + excluded.quantity
        """, (warehouse_id, product_id, quantity))

        # Registrar en kardex / historial
        ref = f"Alta de mercancía - Entrada a Almacén {warehouse_id}"
        if data.get("reference"):
            ref += f" ({data['reference']})"

        cursor.execute("""
        INSERT INTO stock_movements (product_id, warehouse_id, movement_type, quantity, reference)
        VALUES (?, ?, 'ENTRADA', ?, ?)
        """, (product_id, warehouse_id, quantity, ref))

        conn.commit()

        # Obtener nuevo stock total
        cursor.execute("SELECT SUM(quantity) FROM warehouse_stock WHERE product_id = ?", (product_id,))
        new_total = cursor.fetchone()[0] or 0

        return {
            "success": True,
            "product_id": product_id,
            "product_name": prod_name,
            "warehouse_id": warehouse_id,
            "added_quantity": quantity,
            "new_total_stock": new_total
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def transfer_stock(product_id, from_warehouse_id, to_warehouse_id, quantity):
    """
    Traspaso entre almacenes.
    """
    product_id = int(product_id)
    from_w = int(from_warehouse_id)
    to_w = int(to_warehouse_id)
    qty = int(quantity)

    if from_w == to_w:
        raise ValueError("El almacén origen y destino no pueden ser el mismo.")
    if qty <= 0:
        raise ValueError("La cantidad a traspasar debe ser mayor a 0.")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Verificar stock en almacén origen
        cursor.execute("""
        SELECT quantity FROM warehouse_stock WHERE warehouse_id = ? AND product_id = ?
        """, (from_w, product_id))
        row = cursor.fetchone()
        current_stock = row["quantity"] if row else 0

        if current_stock < qty:
            raise ValueError(f"Stock insuficiente en Almacén {from_w}. Disponible: {current_stock}, Solicitado: {qty}")

        # Descontar del origen
        cursor.execute("""
        UPDATE warehouse_stock SET quantity = quantity - ? WHERE warehouse_id = ? AND product_id = ?
        """, (qty, from_w, product_id))

        # Sumar al destino
        cursor.execute("""
        INSERT INTO warehouse_stock (warehouse_id, product_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(warehouse_id, product_id) 
        DO UPDATE SET quantity = quantity + excluded.quantity
        """, (to_w, product_id, qty))

        # Movimientos Kardex
        cursor.execute("""
        INSERT INTO stock_movements (product_id, warehouse_id, movement_type, quantity, reference)
        VALUES (?, ?, 'TRASPASO_ORIGEN', ?, ?)
        """, (product_id, from_w, -qty, f"Traspaso enviado a Almacén {to_w}"))

        cursor.execute("""
        INSERT INTO stock_movements (product_id, warehouse_id, movement_type, quantity, reference)
        VALUES (?, ?, 'TRASPASO_DESTINO', ?, ?)
        """, (product_id, to_w, qty, f"Traspaso recibido de Almacén {from_w}"))

        conn.commit()
        return {"success": True, "transferred": qty, "from": from_w, "to": to_w}
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def process_client_purchase(data):
    """
    Procesa la compra del cliente.
    REGLA: Se descuenta del almacén con más stock de ese producto.
    Si se requiere más cantidad de la que tiene el almacén líder, se completa
    con el siguiente almacén con mayor stock.
    """
    items = data.get("items", [])
    customer_name = data.get("customer_name", "Cliente Mostrador").strip()
    customer_phone = data.get("customer_phone", "").strip()

    if not items:
        raise ValueError("El carrito de compras está vacío.")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Paso 1: Validar stock total suficiente para cada producto antes de aplicar cambios
        validated_items = []
        total_order_amount = 0.0

        for item in items:
            product_id = int(item["product_id"])
            qty_requested = int(item["quantity"])

            if qty_requested <= 0:
                continue

            cursor.execute("SELECT id, name, price FROM products WHERE id = ?", (product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise ValueError(f"Producto con ID {product_id} no existe.")

            # Consultar stock por almacén ordenado de mayor a menor
            cursor.execute("""
            SELECT warehouse_id, quantity 
            FROM warehouse_stock 
            WHERE product_id = ? AND quantity > 0
            ORDER BY quantity DESC, warehouse_id ASC
            """, (product_id,))
            warehouse_stocks = cursor.fetchall()

            total_available = sum(ws["quantity"] for ws in warehouse_stocks)
            if total_available < qty_requested:
                raise ValueError(
                    f"Stock insuficiente para '{prod['name']}'. "
                    f"Disponible total: {total_available}, Solicitado: {qty_requested}"
                )

            item_subtotal = prod["price"] * qty_requested
            total_order_amount += item_subtotal

            validated_items.append({
                "product_id": product_id,
                "name": prod["name"],
                "unit_price": prod["price"],
                "qty_requested": qty_requested,
                "warehouse_stocks": warehouse_stocks,
                "subtotal": item_subtotal
            })

        # Paso 2: Crear la orden
        cursor.execute("""
        INSERT INTO orders (customer_name, customer_phone, total, status)
        VALUES (?, ?, ?, 'CONFIRMADO')
        """, (customer_name, customer_phone, total_order_amount))
        order_id = cursor.lastrowid

        # Registrar log inicial de estatus
        cursor.execute("""
        INSERT INTO order_status_logs (order_id, status, notes)
        VALUES (?, 'CONFIRMADO', 'Pedido recibido y confirmado desde el catálogo')
        """, (order_id,))

        # Paso 3: Aplicar deducciones del almacén con mayor stock
        deduction_details = []

        for v_item in validated_items:
            product_id = v_item["product_id"]
            qty_needed = v_item["qty_requested"]

            # Reconsultar stocks actuales dentro de la transacción
            cursor.execute("""
            SELECT warehouse_id, quantity 
            FROM warehouse_stock 
            WHERE product_id = ? AND quantity > 0
            ORDER BY quantity DESC, warehouse_id ASC
            """, (product_id,))
            current_w_stocks = [dict(w) for w in cursor.fetchall()]

            for w_stock in current_w_stocks:
                if qty_needed <= 0:
                    break
                w_id = w_stock["warehouse_id"]
                w_qty = w_stock["quantity"]

                # Descontar lo máximo posible de este almacén
                deduct = min(w_qty, qty_needed)

                # Actualizar stock del almacén
                cursor.execute("""
                UPDATE warehouse_stock 
                SET quantity = quantity - ? 
                WHERE warehouse_id = ? AND product_id = ?
                """, (deduct, w_id, product_id))

                # Registrar detalle de orden
                cursor.execute("""
                INSERT INTO order_items (order_id, product_id, warehouse_id, quantity, unit_price, subtotal)
                VALUES (?, ?, ?, ?, ?, ?)
                """, (order_id, product_id, w_id, deduct, v_item["unit_price"], deduct * v_item["unit_price"]))

                # Registrar movimiento Kardex
                cursor.execute("""
                INSERT INTO stock_movements (product_id, warehouse_id, movement_type, quantity, reference)
                VALUES (?, ?, 'VENTA_CLIENTE', ?, ?)
                """, (product_id, w_id, -deduct, f"Venta Orden #{order_id} a {customer_name}"))

                deduction_details.append({
                    "product_name": v_item["name"],
                    "warehouse_id": w_id,
                    "deducted": deduct
                })

                qty_needed -= deduct

        conn.commit()

        return {
            "success": True,
            "order_id": order_id,
            "customer_name": customer_name,
            "total": total_order_amount,
            "items_count": len(validated_items),
            "deductions": deduction_details
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_kardex_movements(limit=50):
    """Obtiene los últimos movimientos de stock."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT 
        sm.id,
        sm.movement_type,
        sm.quantity,
        sm.reference,
        sm.created_at,
        p.barcode,
        p.name AS product_name,
        w.name AS warehouse_name
    FROM stock_movements sm
    JOIN products p ON sm.product_id = p.id
    LEFT JOIN warehouses w ON sm.warehouse_id = w.id
    ORDER BY sm.id DESC
    LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def get_dashboard_metrics():
    """Métricas clave para la pantalla principal de administración."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM products")
    total_skus = cursor.fetchone()[0]

    cursor.execute("SELECT COALESCE(SUM(quantity), 0) FROM warehouse_stock")
    total_units = cursor.fetchone()[0]

    cursor.execute("""
    SELECT COALESCE(SUM(ws.quantity * p.price), 0) 
    FROM warehouse_stock ws
    JOIN products p ON ws.product_id = p.id
    """)
    total_value = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM orders")
    total_orders = cursor.fetchone()[0]

    # Unidades por almacén
    cursor.execute("""
    SELECT warehouse_id, COALESCE(SUM(quantity), 0) as total
    FROM warehouse_stock
    GROUP BY warehouse_id
    ORDER BY warehouse_id ASC
    """)
    warehouse_distribution = {row["warehouse_id"]: row["total"] for row in cursor.fetchall()}

    conn.close()

    return {
        "total_skus": total_skus,
        "total_units": total_units,
        "total_value": total_value,
        "total_orders": total_orders,
        "alm_1_units": warehouse_distribution.get(1, 0),
        "alm_2_units": warehouse_distribution.get(2, 0),
        "alm_3_units": warehouse_distribution.get(3, 0)
    }

ORDER_STATUSES = [
    {
        "key": "CONFIRMADO",
        "label": "Pedido confirmado",
        "description": "Tu pedido ha sido recibido y confirmado en el sistema.",
        "icon": "📝",
        "badge_class": "badge-status-confirmado",
        "step": 1
    },
    {
        "key": "EMPACADO",
        "label": "Empacado",
        "description": "El personal de bodega ha empacado tus productos con cuidado.",
        "icon": "📦",
        "badge_class": "badge-status-empacado",
        "step": 2
    },
    {
        "key": "CON_REPARTIDOR",
        "label": "El repartidor ya cuenta con tu pedido",
        "description": "El paquete fue entregado al equipo de reparto o paquetería.",
        "icon": "🛵",
        "badge_class": "badge-status-repartidor",
        "step": 3
    },
    {
        "key": "EN_CAMINO",
        "label": "Pedido en camino",
        "description": "El repartidor va en ruta hacia la dirección de entrega.",
        "icon": "🚚",
        "badge_class": "badge-status-camino",
        "step": 4
    },
    {
        "key": "ENTREGADO",
        "label": "Pedido entregado",
        "description": "¡El pedido ha sido entregado satisfactoriamente!",
        "icon": "🎉",
        "badge_class": "badge-status-entregado",
        "step": 5
    }
]

STATUS_LOOKUP = {s["key"]: s for s in ORDER_STATUSES}

def get_orders_list(status=None, limit=100):
    """Obtiene la lista de pedidos con sus productos y estatus para el panel admin."""
    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT 
        o.id,
        o.customer_name,
        o.customer_phone,
        o.total,
        COALESCE(o.status, 'CONFIRMADO') AS status,
        o.created_at,
        COALESCE(o.updated_at, o.created_at) AS updated_at
    FROM orders o
    """
    params = []
    if status and status != 'all':
        query += " WHERE o.status = ?"
        params.append(status)

    query += " ORDER BY o.id DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    orders = [dict(r) for r in cursor.fetchall()]

    for order in orders:
        cursor.execute("""
        SELECT 
            oi.id,
            oi.product_id,
            oi.warehouse_id,
            oi.quantity,
            oi.unit_price,
            oi.subtotal,
            p.name AS product_name,
            p.barcode,
            p.image_url,
            w.name AS warehouse_name
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        LEFT JOIN warehouses w ON oi.warehouse_id = w.id
        WHERE oi.order_id = ?
        """, (order["id"],))
        order["items"] = [dict(i) for i in cursor.fetchall()]
        order["status_info"] = STATUS_LOOKUP.get(order["status"], STATUS_LOOKUP["CONFIRMADO"])
        order["code"] = f"PED-{str(order['id']).zfill(3)}"

    conn.close()
    return orders

def update_order_status(order_id, new_status, notes=None):
    """Actualiza el estatus de un pedido y deja registro en historial."""
    if new_status not in STATUS_LOOKUP:
        raise ValueError(f"Estatus inválido: {new_status}")

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, status FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()
        if not order:
            raise ValueError(f"No existe el pedido #{order_id}")

        old_status = order["status"]
        status_label = STATUS_LOOKUP[new_status]["label"]
        log_note = notes if notes else f"Estatus actualizado a: {status_label}"

        cursor.execute("""
        UPDATE orders 
        SET status = ?, updated_at = CURRENT_TIMESTAMP 
        WHERE id = ?
        """, (new_status, order_id))

        cursor.execute("""
        INSERT INTO order_status_logs (order_id, status, notes)
        VALUES (?, ?, ?)
        """, (order_id, new_status, log_note))

        conn.commit()
        return {
            "success": True,
            "order_id": order_id,
            "old_status": old_status,
            "new_status": new_status,
            "status_label": status_label
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_order_tracking(identifier):
    """
    Busca un pedido para el rastreo del cliente.
    Acepta el número de pedido (ej: '001', '1', 'PED-001') o el teléfono del cliente.
    """
    clean_id = str(identifier).strip().upper().replace("PED-", "").replace("#", "")
    conn = get_connection()
    cursor = conn.cursor()

    order = None
    if clean_id.isdigit():
        order_id = int(clean_id)
        cursor.execute("""
        SELECT id, customer_name, customer_phone, total, COALESCE(status, 'CONFIRMADO') as status, created_at, COALESCE(updated_at, created_at) as updated_at
        FROM orders WHERE id = ?
        """, (order_id,))
        row = cursor.fetchone()
        if row:
            order = dict(row)

    if not order:
        # Intentar buscar por teléfono si el usuario escribió su número
        cursor.execute("""
        SELECT id, customer_name, customer_phone, total, COALESCE(status, 'CONFIRMADO') as status, created_at, COALESCE(updated_at, created_at) as updated_at
        FROM orders WHERE customer_phone = ? ORDER BY id DESC LIMIT 1
        """, (identifier.strip(),))
        row = cursor.fetchone()
        if row:
            order = dict(row)

    if not order:
        conn.close()
        return None

    # Obtener productos
    cursor.execute("""
    SELECT 
        oi.quantity,
        oi.unit_price,
        oi.subtotal,
        p.name AS product_name,
        p.image_url,
        p.barcode
    FROM order_items oi
    JOIN products p ON oi.product_id = p.id
    WHERE oi.order_id = ?
    """, (order["id"],))
    order["items"] = [dict(i) for i in cursor.fetchall()]

    # Obtener historial de estatus
    cursor.execute("""
    SELECT status, notes, created_at 
    FROM order_status_logs 
    WHERE order_id = ? 
    ORDER BY id ASC
    """, (order["id"],))
    logs = [dict(l) for l in cursor.fetchall()]
    order["logs"] = logs

    # Armar la línea de tiempo completa (timeline) de los 5 pasos
    current_status = order["status"]
    current_info = STATUS_LOOKUP.get(current_status, STATUS_LOOKUP["CONFIRMADO"])
    current_step = current_info["step"]

    timeline = []
    for s in ORDER_STATUSES:
        step_num = s["step"]
        # Encontrar si hay fecha en logs
        log_match = next((l for l in logs if l["status"] == s["key"]), None)
        is_completed = step_num <= current_step
        is_current = step_num == current_step
        
        timeline.append({
            "step": step_num,
            "key": s["key"],
            "label": s["label"],
            "description": s["description"],
            "icon": s["icon"],
            "completed": is_completed,
            "current": is_current,
            "timestamp": log_match["created_at"] if log_match else (order["updated_at"] if is_current else None),
            "notes": log_match["notes"] if log_match else None
        })

    order["code"] = f"PED-{str(order['id']).zfill(3)}"
    order["status_info"] = current_info
    order["timeline"] = timeline

    conn.close()
    return order
