# TechStore — Tienda Virtual Flask con RBAC y SQLite

[![CI](https://github.com/thelimmp/tienda-virtual-flask/actions/workflows/ci.yml/badge.svg)](https://github.com/thelimmp/tienda-virtual-flask/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-10B981?style=flat-square)

Aplicación web de comercio electrónico desarrollada con **Python, Flask, SQLite y Bootstrap 5** que implementa autenticación, **control de acceso por roles (RBAC)**, inventario con stock real, búsqueda y filtrado en vivo, modo claro/oscuro, vista rápida en modal, carrito AJAX sin recargar y flujo completo de pedidos.

## Características principales

- **Interfaz moderna:** navbar *sticky* con glassmorphism, tipografía `Plus Jakarta Sans`, Bootstrap Icons y **modo claro/oscuro** persistente (`localStorage`).
- **Catálogo interactivo:** buscador por nombre/descripción/specs, filtros por categoría, ordenamiento (*Relevancia, Menor precio, Mayor precio, Mejor valorados*), badges (*Oferta / Nuevo / Más vendido*) y **modal de vista rápida**.
- **Carrito AJAX en 2 columnas:** actualización sin recargar mediante `fetch` + *toasts*, barra de envío gratis desde $200, validación de stock máximo y cupón demo **`PROMO10` (10 % de descuento)**.
- **Persistencia SQLite (`instance/tienda.db`):** tablas `usuarios`, `productos`, `pedidos` y `pedido_items` con claves foráneas y descuento atómico de stock en transacción.
- **Panel Admin completo:** KPIs de inventario e ingresos, subida de imágenes (PNG/JPG/JPEG/WEBP, máx. 2 MB), archivo automático de productos con pedidos históricos y gestión de estados (`Pagado`, `Enviado`, `Entregado`).
- **Seguridad básica:** contraseñas hasheadas con Werkzeug, `SECRET_KEY` por entorno, protección contra escalación de rol y bloqueo de redirecciones `next` externas.

## Roles y permisos

| Funcionalidad | Visitante | Cliente (`cliente`) | Dueño / Admin (`admin`) |
| :--- | :---: | :---: | :---: |
| Buscar, filtrar, ordenar y ver vista rápida | ✅ | ✅ | ✅ |
| Agregar al carrito y aplicar cupón (`PROMO10`) | ✅ | ✅ | ❌ (`403`) |
| Finalizar compra (`/checkout`) y descontar stock | Redirige a login | ✅ | ❌ (`403`) |
| Ver historial de compras (`/mis-pedidos`) | ❌ | ✅ | ❌ (`403`) |
| Panel Admin y KPIs (`/admin`) | ❌ | ❌ (`403`) | ✅ |
| Crear, editar y archivar productos e imágenes | ❌ | ❌ (`403`) | ✅ |
| Gestionar y actualizar estado de pedidos | ❌ | ❌ (`403`) | ✅ |

> **Cuentas demo precargadas** (también disponibles con acceso rápido en `/login`):
> - **Dueño / Admin:** `admin@techstore.demo` / `Admin123!`
> - **Cliente:** `cliente@techstore.demo` / `Cliente123!`

*(Los nuevos registros en `/registro` reciben siempre el rol `cliente` en servidor).*

## Inicio rápido

```bash
git clone https://github.com/thelimmp/tienda-virtual-flask.git
cd tienda-virtual-flask
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abre `http://127.0.0.1:5000`. La base SQLite `instance/tienda.db` se crea y siembra automáticamente al iniciar.

### Variables de entorno opcionales

- `SECRET_KEY`: clave secreta para cookies de sesión.
- `FLASK_DEBUG`: establece `1` solo en desarrollo local.

### Despliegue en Render

El repositorio incluye `render.yaml` configurado con `gunicorn app:app` y generación automática de `SECRET_KEY`.

## Pruebas y CI

```bash
pip install pytest
pytest -v
```

GitHub Actions (`.github/workflows/ci.yml`) ejecuta la suite `pytest` (RBAC, CRUD, carrito y checkout) en Python 3.12 en cada `push` y `pull_request`.

## Estructura del proyecto

```text
tienda-virtual-flask/
├── .github/workflows/ci.yml   # Pipeline CI (pytest en Python 3.12)
├── app.py                     # Fábrica create_app, rutas, auth y RBAC
├── database.py                # Esquema y operaciones SQLite
├── data/seed_productos.py     # Catálogo inicial (10 productos)
├── static/                    # CSS claro/oscuro, JS (AJAX/toasts) e imágenes
├── templates/                 # Vistas cliente, checkout y panel admin
├── tests/test_app.py          # Pruebas pytest
├── render.yaml
├── requirements.txt
├── LICENSE
└── README.md
```

## Autor y Licencia

Desarrollado por **Andersson C.** ([@thelimmp](https://github.com/thelimmp)).  
Distribuido bajo la licencia [MIT](LICENSE).
