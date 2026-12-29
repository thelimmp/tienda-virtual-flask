import io
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
import database as db


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test_tienda.db"
    upload_dir = tmp_path / "uploads"
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(db_file),
            "UPLOAD_FOLDER": str(upload_dir),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


def login(client, email, password):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def test_catalog_search_filter_sort_and_quick_view(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Tech" in res.data
    assert b"static/css/style.css" in res.data
    assert b"static/js/main.js" in res.data

    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/main.js").status_code == 200

    # Búsqueda
    search = client.get("/?q=Auriculares")
    assert search.status_code == 200
    assert b"Auriculares Inal" in search.data
    assert b"Laptop Gamer Pro 16" not in search.data

    # Categoría
    cat = client.get("/categoria/Audio")
    assert cat.status_code == 200
    assert b"Altavoz Bluetooth Studio" in cat.data
    assert b"Teclado Mec" not in cat.data

    # Orden por precio ascendente
    asc = client.get("/?orden=precio_asc")
    body = asc.data.decode("utf-8")
    assert body.index("Cargador Rápido GaN 65W") < body.index("Laptop Gamer Pro 16")

    # API vista rápida
    detail = client.get("/api/productos/1")
    assert detail.status_code == 200
    payload = detail.get_json()
    assert payload["success"] is True
    assert payload["producto"]["nombre"] == "Laptop Gamer Pro 16"
    assert len(payload["producto"]["specs_list"]) == 3


def test_register_always_creates_cliente_role(app, client):
    # Intento de escalación enviando rol="admin" en el formulario
    res = client.post(
        "/registro",
        data={
            "nombre": "Ana Torres",
            "email": "ana@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
            "rol": "admin",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    user = db.obtener_usuario_por_email(app.config["DATABASE"], "ana@example.com")
    assert user is not None
    assert user["rol"] == "cliente"

    # Un cliente registrado tampoco puede acceder al panel admin
    admin_res = client.get("/admin")
    assert admin_res.status_code == 403


def test_invalid_login_returns_401(client):
    res = client.post(
        "/login",
        data={"email": "admin@techstore.demo", "password": "wrong"},
    )
    assert res.status_code == 401
    assert "incorrectos".encode("utf-8") in res.data


def test_rbac_restrictions(client):
    # Visitante -> redirige a login en /admin y /mis-pedidos
    assert client.get("/admin").status_code == 302
    assert "/login" in client.get("/admin").headers["Location"]
    assert client.get("/mis-pedidos").status_code == 302

    # Cliente -> bloqueado en todas las rutas admin
    login(client, "cliente@techstore.demo", "Cliente123!")
    assert client.get("/admin").status_code == 403
    assert client.get("/admin/productos/nuevo").status_code == 403
    assert (
        client.post(
            "/admin/productos/nuevo",
            data={"nombre": "Hack", "categoria": "Audio", "precio": "1", "stock": "1"},
        ).status_code
        == 403
    )
    assert client.post("/admin/productos/1/eliminar").status_code == 403
    client.post("/logout")

    # Admin -> bloqueado en acciones de compra/carrito
    login(client, "admin@techstore.demo", "Admin123!")
    assert client.get("/admin").status_code == 200
    assert client.get("/carrito").status_code == 403
    assert client.get("/agregar_al_carrito/1").status_code == 403
    assert client.get("/mis-pedidos").status_code == 403

    api_add = client.post("/api/carrito/agregar", json={"producto_id": 1})
    assert api_add.status_code == 403
    assert api_add.get_json()["success"] is False

    api_upd = client.post("/actualizar_carrito", json={"producto_id": 1, "accion": "incrementar"})
    assert api_upd.status_code == 403

    checkout = client.post("/checkout")
    assert checkout.status_code == 403


def test_admin_product_crud_and_upload_validation(app, client):
    login(client, "admin@techstore.demo", "Admin123!")

    # Rechazar archivo con extensión no permitida
    bad_upload = client.post(
        "/admin/productos/nuevo",
        data={
            "nombre": "Producto Malicioso",
            "categoria": "Audio",
            "precio": "99",
            "stock": "5",
            "activo": "1",
            "imagen_file": (io.BytesIO(b"fake"), "shell.exe"),
        },
        content_type="multipart/form-data",
    )
    assert bad_upload.status_code == 400
    assert b"Formato de imagen no permitido" in bad_upload.data

    # Crear producto válido con PNG mínimo
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    create_res = client.post(
        "/admin/productos/nuevo",
        data={
            "nombre": "Micrófono USB Pro",
            "categoria": "Audio",
            "precio": "79.90",
            "precio_anterior": "99.90",
            "stock": "7",
            "badge": "Nuevo",
            "rating": "4.8",
            "descripcion": "Micrófono cardioide para streaming y reuniones.",
            "specs": "USB-C|Patrón cardioide|Filtro pop integrado",
            "activo": "1",
            "imagen_file": (io.BytesIO(png_bytes), "mic.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert create_res.status_code == 200
    assert "Micrófono USB Pro".encode("utf-8") in create_res.data

    productos = db.listar_productos(app.config["DATABASE"], q="Micrófono", solo_activos=False)
    assert len(productos) == 1
    nuevo = productos[0]
    assert nuevo["imagen"].startswith("uploads/")

    # Editar producto
    edit_res = client.post(
        f"/admin/productos/{nuevo['id']}/editar",
        data={
            "nombre": "Micrófono USB Studio",
            "categoria": "Audio",
            "precio": "69.90",
            "stock": "12",
            "badge": "Oferta",
            "rating": "4.9",
            "descripcion": "Versión actualizada.",
            "specs": "USB-C|24-bit",
            "activo": "1",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    actualizado = db.obtener_producto(app.config["DATABASE"], nuevo["id"])
    assert actualizado["nombre"] == "Micrófono USB Studio"
    assert actualizado["stock"] == 12

    # Eliminar producto sin pedidos -> borrado físico
    del_res = client.post(f"/admin/productos/{nuevo['id']}/eliminar", follow_redirects=True)
    assert del_res.status_code == 200
    assert db.obtener_producto(app.config["DATABASE"], nuevo["id"]) is None


def test_full_customer_cart_coupon_checkout_and_admin_order_flow(app, client):
    # Visitante agrega un producto y conserva carrito al hacer login como Cliente
    # Producto id=8 -> Monitor 4K IPS 27" ($499.99, stock=4)
    add1 = client.post("/api/carrito/agregar", json={"producto_id": 8})
    assert add1.status_code == 200
    assert add1.get_json()["carrito_count"] == 1

    # Intentar superar stock (stock=4)
    for _ in range(3):
        assert client.post("/api/carrito/agregar", json={"producto_id": 8}).status_code == 200
    over_stock = client.post("/api/carrito/agregar", json={"producto_id": 8})
    assert over_stock.status_code == 400
    assert "stock" in over_stock.get_json()["error"].lower()

    # Decrementar a 2 unidades
    upd = client.post("/actualizar_carrito", json={"producto_id": 8, "accion": "decrementar"})
    assert upd.status_code == 200
    assert upd.get_json()["carrito_count"] == 3
    upd2 = client.post("/actualizar_carrito", json={"producto_id": 8, "accion": "decrementar"})
    assert upd2.get_json()["carrito_count"] == 2

    # Cupón inválido y válido
    bad_coupon = client.post("/api/carrito/cupon", json={"cupon": "NOEXISTE"})
    assert bad_coupon.status_code == 400
    good_coupon = client.post("/api/carrito/cupon", json={"cupon": "PROMO10"})
    assert good_coupon.status_code == 200
    c_data = good_coupon.get_json()
    assert c_data["subtotal"] == 999.98
    assert c_data["descuento"] == 100.0
    assert c_data["envio"] == 0.0  # > $200
    assert c_data["total"] == 899.98

    # Checkout sin login -> redirige a /login?next=/carrito
    guest_checkout = client.post("/checkout")
    assert guest_checkout.status_code == 302
    assert "/login" in guest_checkout.headers["Location"]

    # Login como cliente -> conserva carrito y finaliza compra
    login(client, "cliente@techstore.demo", "Cliente123!")
    paid = client.post("/checkout", follow_redirects=True)
    assert paid.status_code == 200
    assert "Compra confirmada".encode("utf-8") in paid.data
    assert b"$899.98" in paid.data

    # Verificar descuento real de stock (4 -> 2)
    monitor = db.obtener_producto(app.config["DATABASE"], 8)
    assert monitor["stock"] == 2

    # Verificar que aparece en Mis pedidos
    pedidos = db.listar_todos_los_pedidos(app.config["DATABASE"])
    assert len(pedidos) == 1
    pedido_id = pedidos[0]["id"]
    assert pedidos[0]["estado"] == "Pagado"

    # Admin cambia estado del pedido a Enviado y archiva (no borra) producto con historial
    client.post("/logout")
    login(client, "admin@techstore.demo", "Admin123!")
    status_res = client.post(
        f"/admin/pedidos/{pedido_id}/estado",
        data={"estado": "Enviado"},
        follow_redirects=True,
    )
    assert status_res.status_code == 200
    pedidos_after = db.listar_todos_los_pedidos(app.config["DATABASE"])
    assert pedidos_after[0]["estado"] == "Enviado"

    archive_res = client.post("/admin/productos/8/eliminar", follow_redirects=True)
    assert archive_res.status_code == 200
    assert b"archivado" in archive_res.data
    assert db.obtener_producto(app.config["DATABASE"], 8)["activo"] == 0
