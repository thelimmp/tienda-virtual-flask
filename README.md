# Tienda Virtual Flask

Aplicación web de comercio electrónico desarrollada con **Python, Flask y Bootstrap 5** que implementa un catálogo de productos, filtrado por categorías, carrito de compras basado en sesiones con actualización dinámica (`fetch`) y flujo de compra simulada.

## Características

- **Catálogo responsive** con 10 productos y filtro por categorías ordenadas alfabéticamente.
- **Carrito basado en sesiones** con contador total real de unidades en la barra de navegación.
- **Actualización dinámica vía JSON** (`POST /actualizar_carrito`) para incrementar, decrementar o eliminar productos.
- **Compra simulada (`POST /checkout`)** con confirmación mediante mensajes flash y vaciado del carrito.
- **Imágenes optimizadas** en `static/images/` y configuración lista para despliegue en **Render**.
- **Pruebas automatizadas** con `pytest`.

## Rutas principales

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/` | Catálogo completo de productos |
| `GET` | `/categoria/<nombre_categoria>` | Filtrado de productos por categoría |
| `GET` | `/agregar_al_carrito/<int:producto_id>` | Agrega un producto al carrito de sesión |
| `GET` | `/carrito` | Vista detallada del carrito y total |
| `POST` | `/actualizar_carrito` | Incrementa, decrementa o elimina un producto (JSON) |
| `POST` | `/checkout` | Simula el pago y limpia el carrito |

## Estructura del proyecto

```text
tienda-virtual-flask/
├── app.py                  # Aplicación y rutas Flask
├── render.yaml             # Configuración de despliegue en Render
├── requirements.txt        # Dependencias mínimas de producción
├── static/
│   ├── css/style.css       # Estilos personalizados
│   └── images/             # Imágenes optimizadas de productos
├── templates/
│   ├── base.html           # Plantilla base con navbar y alertas flash
│   ├── index.html          # Catálogo y filtros
│   └── carrito.html        # Carrito interactivo y checkout
├── tests/
│   └── test_app.py         # Pruebas funcionales con pytest
├── .gitignore
├── LICENSE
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

Abre `http://127.0.0.1:5000` en tu navegador.

### Variables de entorno opcionales

- `SECRET_KEY`: clave secreta para firmar las cookies de sesión (en producción es obligatoria para mantener sesiones entre reinicios/workers).
- `FLASK_DEBUG`: establece `1` solo para depuración local.

## Pruebas

```bash
pip install pytest
pytest -v
```

## Despliegue en Render

El repositorio incluye `render.yaml` configurado con `gunicorn app:app` y generación automática de `SECRET_KEY`.

## Licencia

Distribuido bajo la licencia [MIT](LICENSE).
