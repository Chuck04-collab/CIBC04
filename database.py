"""
Módulo de Base de Datos para el Sistema de Inventario Multi-Almacén.
Maneja SQLite, tablas para productos, almacenes, stock y movimientos.
"""

import sqlite3
import os
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inventario.db")

def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Tabla de Almacenes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS warehouses (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        description TEXT
    );
    """)

    # 2. Tabla de Productos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        barcode TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        cost REAL DEFAULT 0.0,
        image_url TEXT,
        description TEXT,
        min_stock INTEGER DEFAULT 10,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 3. Tabla de Stock por Almacén
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS warehouse_stock (
        warehouse_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (warehouse_id, product_id),
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    );
    """)

    # 4. Tabla de Movimientos / Kardex
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stock_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        warehouse_id INTEGER,
        movement_type TEXT NOT NULL, -- 'ENTRADA', 'SALIDA', 'TRASPASO_ORIGEN', 'TRASPASO_DESTINO', 'VENTA_CLIENTE'
        quantity INTEGER NOT NULL,
        reference TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    # 5. Tabla de Órdenes / Ventas de Clientes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT,
        customer_phone TEXT,
        total REAL NOT NULL,
        status TEXT DEFAULT 'CONFIRMADO',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Asegurar columnas si la tabla ya existía
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN status TEXT DEFAULT 'CONFIRMADO'")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    except Exception:
        pass

    # 6. Tabla de Detalles de Orden
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        subtotal REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id),
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
    );
    """)

    # 7. Tabla de Historial de Estatus de Pedidos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_status_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders(id)
    );
    """)

    # Inicializar los 3 almacenes si no existen
    cursor.execute("SELECT COUNT(*) FROM warehouses")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("""
        INSERT INTO warehouses (id, name, description) VALUES (?, ?, ?)
        """, [
            (1, "Almacén 1", "Bodega de recepción y almacenamiento principal"),
            (2, "Almacén 2", "Bodega secundaria de distribución"),
            (3, "Almacén 3", "Bodega de reserva y exhibición")
        ])

    conn.commit()
    conn.close()

def seed_sample_data():
    """Inserta productos de muestra típicos de importación china si la BD está vacía."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        sample_products = [
            (
                "7501001001", "Taza de Cerámica Marmolada con Tapa y Cuchara",
                "Cerámica / Tazas", 125.00, 42.00,
                "https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?w=400&q=80",
                "Taza elegante acabado mate marmolado, capacidad 380ml, incluye cuchara dorada.", 15
            ),
            (
                "7501001002", "Taza Cerámica Gatito Kawaii 3D",
                "Cerámica / Tazas", 98.00, 31.50,
                "https://images.unsplash.com/photo-1577937927133-66ef06acdf18?w=400&q=80",
                "Taza con relieve 3D de gato, orejitas en borde, cerámica esmaltada brillante.", 20
            ),
            (
                "7502002001", "Termo Inteligente Digital con Sensor de Temp 500ml",
                "Termos", 185.00, 68.00,
                "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=400&q=80",
                "Acero inoxidable 304, pantalla LED táctil en tapa que indica temperatura.", 25
            ),
            (
                "7502002002", "Termo Deportivo Degradado con Popote 1000ml",
                "Termos", 145.00, 52.00,
                "https://images.unsplash.com/photo-1517256064527-09c73fc73e38?w=400&q=80",
                "Botella motivacional libre de BPA, doble pared térmica y agarradera ergonómica.", 15
            ),
            (
                "7503003001", "Florero Nórdico de Cerámica Blanco Mate Donut",
                "Decoración / Adornos", 210.00, 75.00,
                "https://images.unsplash.com/photo-1612196808214-b8e1d6145a8c?w=400&q=80",
                "Diseño moderno en forma de dona circular hueca, ideal para flores secas o pampa.", 10
            ),
            (
                "7503003002", "Escultura Geométrica Perro Globo Cerámica Metalizada",
                "Decoración / Adornos", 260.00, 95.00,
                "https://images.unsplash.com/photo-1579783900882-c0d3dad7b119?w=400&q=80",
                "Adorno de mesa estilo pop art galvanizado cromo plata/oro.", 10
            ),
            (
                "7504004001", "Set de 4 Platos Hondos Cerámica Textura Artesanal",
                "Cerámica / Mesa", 340.00, 130.00,
                "https://images.unsplash.com/photo-1590490360182-c33d57733427?w=400&q=80",
                "Vajilla cerámica esmaltada estilo japonés con borde orgánico irregular.", 8
            )
        ]

        for p in sample_products:
            cursor.execute("""
            INSERT INTO products (barcode, name, category, price, cost, image_url, description, min_stock)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, p)
            product_id = cursor.lastrowid

            # Stock inicial en los 3 almacenes para pruebas
            # Producto 1: 50 en Alm 1, 30 en Alm 2, 10 en Alm 3 (Total: 90)
            # Producto 2: 20 en Alm 1, 60 en Alm 2, 15 en Alm 3 (Total: 95)
            # etc.
            if product_id == 1:
                stocks = [(1, 50), (2, 30), (3, 10)]
            elif product_id == 2:
                stocks = [(1, 20), (2, 60), (3, 15)]
            elif product_id == 3:
                stocks = [(1, 80), (2, 40), (3, 20)]
            elif product_id == 4:
                stocks = [(1, 15), (2, 25), (3, 70)]
            elif product_id == 5:
                stocks = [(1, 35), (2, 10), (3, 5)]
            elif product_id == 6:
                stocks = [(1, 12), (2, 18), (3, 8)]
            else:
                stocks = [(1, 25), (2, 15), (3, 20)]

            for w_id, qty in stocks:
                cursor.execute("""
                INSERT INTO warehouse_stock (warehouse_id, product_id, quantity)
                VALUES (?, ?, ?)
                """, (w_id, product_id, qty))
                cursor.execute("""
                INSERT INTO stock_movements (product_id, warehouse_id, movement_type, quantity, reference)
                VALUES (?, ?, 'ENTRADA', ?, 'Carga inicial de muestra')
                """, (product_id, w_id, qty))

        conn.commit()

    conn.close()

if __name__ == "__main__":
    init_db()
    seed_sample_data()
    print("Base de datos inicializada con éxito.")
