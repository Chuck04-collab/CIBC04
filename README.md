# Sistema de Control de Inventario Multi-Almacén

Sistema web desarrollado a la medida para empresa importadora de productos de China (cerámica, tazas, termos y artículos de decoración).

---

## 🚀 Enlaces de Acceso Rápido (Servidor Activo)

El servidor ya está corriendo localmente en tu Mac en el puerto **8080**:

* **Panel Administrativo y de Bodega:** [http://localhost:8080/admin](http://localhost:8080/admin)
* **Portal / Catálogo de Clientes:** [http://localhost:8080/tienda](http://localhost:8080/tienda)

---

## 🎯 Características Principales

### 1. Panel de Administración y Bodega (`/admin`)
* **Inventario General Consolidado:** Muestra la suma total de existencias en los 3 almacenes para cada SKU.
* **Vista por Almacén:** Filtros rápidos para ver exactamente qué mercancía hay físicamente en **Almacén 1**, **Almacén 2** y **Almacén 3**.
* **Recepción y Altas con Código de Barras:**
  * Diseñado para usarse con pistola lectora de código de barras USB/Bluetooth o tecleando el código.
  * Al escanear, si el producto ya existe carga automáticamente sus datos y permite sumar piezas al almacén deseado. Si es nuevo, permite darlo de alta en segundos.
* **Traspasos entre Almacenes:** Permite mover mercancía de una bodega a otra con un clic sin descuadrar el inventario total.
* **Gestión Colaborativa de Pedidos (`🛍️ Gestión de Pedidos`):**
  * Los trabajadores de bodega y repartidores van actualizando el estatus del pedido paso a paso con un solo clic:
    1. 📝 *Pedido Confirmado*
    2. 📦 *Empacado*
    3. 🛵 *El repartidor ya cuenta con tu pedido*
    4. 🚚 *Pedido en camino*
    5. 🎉 *Pedido entregado*
  * Posibilidad de registrar notas internas de entrega o empaque.
* **Kardex y Auditoría:** Historial en tiempo real de cada entrada, salida, traspaso y venta realizada.
* **Exportación a Excel / CSV:** Descarga el inventario completo en un archivo con un solo clic.

### 2. Catálogo Digital de Clientes (`/tienda`)
* **Existencias en Tiempo Real:** El cliente solo ve el inventario general disponible (sin ver datos internos de almacenes).
* **Filtros por Categoría:** Tazas, termos, adornos, floreros, etc.
* **Carrito y Compra Directa:** El cliente selecciona cantidades y confirma su pedido con su nombre y teléfono.
* **Regla de Descuento Automático:** 
  > Al confirmar una compra, el sistema **descuenta las unidades del almacén que tenga más existencias** de ese producto en ese momento. Si un almacén no alcanza a cubrir todo el pedido, toma lo disponible del almacén líder y completa con el segundo con más stock.
* **Rastreador de Estatus en Vivo (`🔍 Rastrear Pedido`):**
  * El cliente puede consultar el estatus en cualquier momento ingresando su **número de pedido (ej: `PED-001` o `1`)** o su **teléfono registrado**.
  * Línea de tiempo visual interactiva de 5 etapas que se ilumina conforme los trabajadores avanzan el pedido, con horas y notas de actualización.

---

## 🛠️ Estructura del Proyecto

* `server.py`: Servidor HTTP multi-hilo en Python (no requiere librerías externas ni instalaciones de pip).
* `database.py`: Estructura SQLite con tablas de almacenes, productos, existencias, movimientos y órdenes.
* `services.py`: Lógica de negocio (consultas consolidadas, altas, traspasos y algoritmo de descuento por almacén líder).
* `static/admin.html`: Interfaz del panel administrativo y de bodega.
* `static/cliente.html`: Interfaz de la tienda/catálogo de clientes.
* `static/style.css`: Estilos visuales modernos y responsivos.
* `inventario.db`: Archivo de base de datos local (puedes respaldarlo con solo copiarlo).
* `iniciar.sh`: Script para iniciar el sistema con un solo clic.

---

## 💡 Cómo volver a iniciar el sistema en el futuro

En una terminal en esta carpeta, ejecuta:
```bash
./iniciar.sh
```
O directamente:
```bash
python3 server.py
```
