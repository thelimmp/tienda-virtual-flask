import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app


@pytest.fixture()
def client():
    app.config.update(TESTING=True, SECRET_KEY="test-secret-key")
    with app.test_client() as test_client:
        yield test_client


def test_index_loads_and_links_stylesheet(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"static/css/style.css" in response.data
    assert b"Laptop Gamer" in response.data
    assert b"Carrito (0)" in response.data


def test_static_css_is_served(client):
    response = client.get("/static/css/style.css")
    assert response.status_code == 200


def test_filter_by_category(client):
    response = client.get("/categoria/Audio")
    assert response.status_code == 200
    assert "Auriculares Inalámbricos".encode("utf-8") in response.data
    assert b"Altavoz Bluetooth" in response.data
    assert b"Laptop Gamer" not in response.data


def test_add_to_cart_and_view_cart(client):
    response = client.get("/agregar_al_carrito/4", follow_redirects=True)
    assert response.status_code == 200
    assert b"Carrito (1)" in response.data

    client.get("/agregar_al_carrito/4", follow_redirects=True)
    cart_response = client.get("/carrito")
    assert cart_response.status_code == 200
    assert b"Carrito (2)" in cart_response.data
    assert b"$299.98" in cart_response.data


def test_update_cart_actions(client):
    client.get("/agregar_al_carrito/6")  # Teclado Mecánico ($89.99)

    inc = client.post("/actualizar_carrito", json={"producto_id": 6, "accion": "incrementar"})
    assert inc.status_code == 200
    assert inc.get_json() == {"success": True, "carrito_count": 2, "total": 179.98}

    dec = client.post("/actualizar_carrito", json={"producto_id": 6, "accion": "decrementar"})
    assert dec.status_code == 200
    assert dec.get_json() == {"success": True, "carrito_count": 1, "total": 89.99}

    bad = client.post("/actualizar_carrito", json={"producto_id": "abc", "accion": "incrementar"})
    assert bad.status_code == 400
    assert bad.get_json()["success"] is False

    invalid_action = client.post("/actualizar_carrito", json={"producto_id": 6, "accion": "otra"})
    assert invalid_action.status_code == 400

    delete = client.post("/actualizar_carrito", json={"producto_id": 6, "accion": "eliminar"})
    assert delete.status_code == 200
    assert delete.get_json() == {"success": True, "carrito_count": 0, "total": 0.0}


def test_checkout_flow(client):
    empty_checkout = client.post("/checkout", follow_redirects=True)
    assert empty_checkout.status_code == 200
    assert "Tu carrito está vacío".encode("utf-8") in empty_checkout.data

    client.get("/agregar_al_carrito/10")  # Cargador Rápido ($29.99)
    paid = client.post("/checkout", follow_redirects=True)
    assert paid.status_code == 200
    assert b"Compra simulada exitosa" in paid.data
    assert b"$29.99" in paid.data
    assert b"Carrito (0)" in paid.data
