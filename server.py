"""
Servidor Web HTTP para el Sistema de Inventario Multi-Almacén.
Construido 100% con la librería estándar de Python (sin dependencias externas).
Soporta peticiones concurrentes con ThreadingHTTPServer.
"""

import os
import json
import mimetypes
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import services

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

class InventoryRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Descomentar si se desea depurar cada petición:
        # print(f"[{self.log_date_time_string()}] {args[0]} {args[1]}")
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, message, status=400):
        self.send_json({"error": str(message), "success": False}, status=status)

    def serve_file(self, filepath, content_type=None):
        if not os.path.exists(filepath) or not os.path.isfile(filepath):
            self.send_error(404, "Archivo no encontrado")
            return

        if not content_type:
            content_type, _ = mimetypes.guess_type(filepath)
            content_type = content_type or "application/octet-stream"

        with open(filepath, "rb") as f:
            content = f.read()

        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8" if "text" in content_type or "javascript" in content_type else content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # Rutas de frontend
        if path in ("/", "/admin", "/admin/"):
            return self.serve_file(os.path.join(STATIC_DIR, "admin.html"), "text/html")
        elif path in ("/tienda", "/tienda/", "/cliente", "/cliente/"):
            return self.serve_file(os.path.join(STATIC_DIR, "cliente.html"), "text/html")
        elif path.startswith("/static/"):
            rel_path = path[len("/static/"):]
            file_path = os.path.join(STATIC_DIR, rel_path)
            return self.serve_file(file_path)

        # Rutas de API
        if path == "/api/inventory":
            w_id = query.get("warehouse_id", [None])[0]
            search = query.get("search", [None])[0]
            category = query.get("category", [None])[0]
            items = services.get_inventory_summary(warehouse_id=w_id, search=search, category=category)
            return self.send_json(items)

        elif path == "/api/catalog":
            search = query.get("search", [None])[0]
            category = query.get("category", [None])[0]
            items = services.get_client_catalog(search=search, category=category)
            return self.send_json(items)

        elif path == "/api/categories":
            cats = services.get_categories()
            return self.send_json(cats)

        elif path == "/api/metrics":
            metrics = services.get_dashboard_metrics()
            return self.send_json(metrics)

        elif path == "/api/movements":
            limit = int(query.get("limit", [50])[0])
            movements = services.get_kardex_movements(limit=limit)
            return self.send_json(movements)

        elif path == "/api/orders":
            status = query.get("status", [None])[0]
            limit = int(query.get("limit", [100])[0])
            orders = services.get_orders_list(status=status, limit=limit)
            return self.send_json(orders)

        elif path == "/api/order/statuses":
            return self.send_json(services.ORDER_STATUSES)

        elif path == "/api/order/track":
            identifier = query.get("id", [""])[0]
            if not identifier:
                return self.send_error_json("Debes proporcionar un número de pedido o teléfono", status=400)
            tracking = services.get_order_tracking(identifier)
            if tracking:
                return self.send_json(tracking)
            else:
                return self.send_error_json("No se encontró ningún pedido con ese identificador", status=404)

        elif path.startswith("/api/product/barcode/"):
            barcode = path[len("/api/product/barcode/"):]
            prod = services.find_product_by_barcode(barcode)
            if prod:
                return self.send_json(prod)
            else:
                return self.send_error_json("Producto no encontrado", status=404)

        else:
            self.send_error(404, "Endpoint no encontrado")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)

        try:
            data = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception as e:
            return self.send_error_json(f"JSON inválido: {e}", status=400)

        try:
            if path == "/api/stock/in":
                # Registrar entrada de mercancía (Bodega)
                result = services.register_stock_in(data)
                return self.send_json(result)

            elif path == "/api/stock/transfer":
                # Traspaso entre almacenes
                product_id = data.get("product_id")
                from_w = data.get("from_warehouse_id")
                to_w = data.get("to_warehouse_id")
                quantity = data.get("quantity")
                result = services.transfer_stock(product_id, from_w, to_w, quantity)
                return self.send_json(result)

            elif path == "/api/checkout":
                # Compra de cliente con descuento del almacén con más stock
                result = services.process_client_purchase(data)
                return self.send_json(result)

            elif path == "/api/order/status":
                # Actualizar estatus de pedido (Trabajadores / Bodega / Repartidor)
                order_id = int(data.get("order_id"))
                new_status = data.get("status")
                notes = data.get("notes")
                result = services.update_order_status(order_id, new_status, notes)
                return self.send_json(result)

            else:
                return self.send_error_json("Ruta POST no encontrada", status=404)

        except Exception as ex:
            return self.send_error_json(str(ex), status=400)

def run_server(port=8080):
    os.makedirs(STATIC_DIR, exist_ok=True)
    server_address = ("0.0.0.0", port)
    httpd = ThreadingHTTPServer(server_address, InventoryRequestHandler)
    print(f"\n=======================================================")
    print(f"  SISTEMA DE INVENTARIO MULTI-ALMACÉN EN LÍNEA")
    print(f"=======================================================")
    print(f"-> Panel de Administración y Bodega : http://localhost:{port}/admin")
    print(f"-> Portal / Catálogo de Clientes   : http://localhost:{port}/tienda")
    print(f"=======================================================\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
        httpd.server_close()

if __name__ == "__main__":
    import database
    database.init_db()
    database.seed_sample_data()
    run_server(8080)
