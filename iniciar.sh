#!/bin/bash

# Script de arranque rápido para el Sistema de Inventario Multi-Almacén
cd "$(dirname "$0")"

echo "=================================================="
echo "  Iniciando Sistema de Inventario Multi-Almacén   "
echo "=================================================="

# Inicializar BD si no existe
python3 database.py

# Abrir el navegador automáticamente en la vista de administración
sleep 1 && open "http://localhost:8080/admin" &

# Ejecutar el servidor web
python3 server.py
