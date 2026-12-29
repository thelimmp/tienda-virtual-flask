# TechStore — E-commerce Flask con Roles (Admin / Cliente) y SQLite

[![CI](https://github.com/thelimmp/tienda-virtual-flask/actions/workflows/ci.yml/badge.svg)](https://github.com/thelimmp/tienda-virtual-flask/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=flat-square)

Aplicación web e-commerce moderna desarrollada con **Python, Flask, SQLite y Bootstrap 5** que implementa autenticación, **control de acceso por roles (RBAC)**, inventario con stock real, búsqueda y filtrado en vivo, modo claro/oscuro, vista rápida en modal, carrito interactivo sin recargar y flujo completo de pedidos.

## Roles y permisos

| Funcionalidad | Visitante | Cliente (`cliente`) | Dueño / Admin (`admin`) |
| :--- | :---: | :---: | :---: |
| Buscar, filtrar, ordenar y ver vista rápida | ✅ | ✅ | ✅ |
| Agregar productos al carrito y aplicar cupón (`PROMO10`) | ✅ | ✅ | ❌ (`403`) |
| Finalizar compra (`/checkout`) y descontar stock | Redirige a login | ✅ | ❌ (`403`) |
| Ver historial de compras (`/mis-pedidos`) | ❌ | ✅ | ❌ (`403`) |
| Panel Admin, KPIs de inventario e ingresos (`/admin`) | ❌ | ❌ (`403`) | ✅ |
| Crear, editar y eliminar/archivar productos e imágenes | ❌ | ❌ (`403`) | ✅ |
| Gestionar y actualizar estado de pedidos | ❌ | ❌ (`403`) | ✅ |

> **Cuentas demo precargadas** (también hay botones de acceso rápido en `/login`):
> - **Dueño / Admin:** `admin@techstore.demo` / `Admin123!`
> - **Cliente:** `cliente@techstore.demo` / `Cliente123!`

*(Los nuevos usuarios registrados en `/registro` reciben siempre el rol `cliente` en servidor).*

## Características principales

- **UI moderna (Minimal Tech Store):** navbar *sticky* con glassmorphism, tipografía `Plus Jakarta Sans`, Bootstrap Icons y **switch de modo claro/oscuro** persistente (`localStorage`).
- **Catálogo interactivo:** buscador por nombre/descripción/specs, píldoras de categoría, ordenamiento (*Relevancia, Menor precio, Mayor precio, Mejor valorados*), badges (*Oferta / Nuevo / Más vendido* + `% descuento`) y **modal de vista rápida**.
- **Carrito en 2 columnas sin recargar:** actualización vía `fetch` + *toasts*, barra de progreso hacia **envío gratis desde $200**, validación de stock máximo y cupón demo **`PROMO10` (10 % off)**.
- **Persistencia en SQLite (`instance/tienda.db`):** tablas `usuarios`, `productos`, `pedidos` y `pedido_items` con claves foráneas y descuento atómico de stock en transacción.
- **Panel Admin completo:** KPIs, subida de imágenes propias (PNG/JPG/JPEG/WEBP, máx. 2 MB) o selector de imágenes del catálogo, archivo automático de productos con pedidos históricos para preservar integridad, y selector de estado de pedidos (`Pagado`, `Enviado`, `Entregado`).
- **Seguridad básica:** contraseñas hasheadas con Werkzeug, `SECRET_KEY` por entorno, protección contra escalación de rol y bloqueo de `next` URLs externas.
- **Integración continua (CI):** pruebas automatizadas ejecutadas en cada `push` y `pull_request` con GitHub Actions.

## Estructura del proyecto

```text
tienda-virtual-flask/
├── .github/
│   └── workflows/ci.yml       # Pipeline CI (pytest en Python 3.12)
├── app.py                     # Fábrica create_app, rutas, auth y RBAC
├── database.py                # Esquema y operaciones SQLite
├── data/
│   ├── __init__.py
│   └── seed_productos.py      # Catálogo inicial (10 productos)
├── static/
│   ├── css/style.css          # Sistema de diseño claro/oscuro
│   ├── js/main.js             # Tema, toasts, AJAX cart y vista rápida
│   ├── images/                # Imágenes optimizadas del catálogo
│   └── uploads/               # Imágenes subidas por Admin (ignorado en Git)
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── carrito.html
│   ├── login.html
│   ├── registro.html
│   ├── mis_pedidos.html
│   ├── admin/
│   │   ├── dashboard.html
│   │   └── producto_form.html
│   └── errors/403.html
├── tests/
│   └── test_app.py            # Pruebas pytest (RBAC, CRUD, carrito, checkout)
├── render.yaml
├── requirements.txt
└── README.md
```

## Instalación y ejecución local

```bash
git clone https://github.com/thelimmp/tienda-virtual-flask.git
cd tienda-virtual-flask
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abre `http://127.0.0.1:5000` en tu navegador. La base SQLite `instance/tienda.db` se crea y siembra automáticamente al arrancar.

## Pruebas automatizadas

```bash
pip install pytest
pytest -v
```

## Despliegue en Render

El repositorio incluye `render.yaml` configurado con `gunicorn app:app` y generación automática de `SECRET_KEY`.

## Variables de entorno opcionales

- `SECRET_KEY`: clave secreta para cookies de sesión.
- `FLASK_DEBUG`: establece `1` solo para desarrollo local.

## Licencia

Distribuido bajo la licencia [MIT](LICENSE).
