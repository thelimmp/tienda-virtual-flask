import os

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)

productos = [
    {"id": 1, "nombre": "Laptop Gamer", "precio": 1299.99, "imagen": "laptop.png", "categoria": "Tecnología"},
    {"id": 2, "nombre": "Smartphone Pro", "precio": 799.99, "imagen": "telefono.png", "categoria": "Tecnología"},
    {"id": 3, "nombre": "Tablet HD", "precio": 349.99, "imagen": "tablet.png", "categoria": "Tecnología"},
    {"id": 4, "nombre": "Auriculares Inalámbricos", "precio": 149.99, "imagen": "auriculares.png", "categoria": "Audio"},
    {"id": 5, "nombre": "Smartwatch", "precio": 199.99, "imagen": "smartwatch.png", "categoria": "Tecnología"},
    {"id": 6, "nombre": "Teclado Mecánico", "precio": 89.99, "imagen": "teclado.png", "categoria": "Periféricos"},
    {"id": 7, "nombre": "Mouse Gaming", "precio": 59.99, "imagen": "mouse.png", "categoria": "Periféricos"},
    {"id": 8, "nombre": "Monitor 4K", "precio": 499.99, "imagen": "monitor.png", "categoria": "Tecnología"},
    {"id": 9, "nombre": "Altavoz Bluetooth", "precio": 129.99, "imagen": "altavoz.png", "categoria": "Audio"},
    {"id": 10, "nombre": "Cargador Rápido", "precio": 29.99, "imagen": "cargador.png", "categoria": "Accesorios"},
]


def obtener_categorias():
    return sorted({p["categoria"] for p in productos})


def calcular_total():
    carrito = session.get("carrito", [])
    return round(sum(item.get("precio", 0.0) * item.get("cantidad", 0) for item in carrito), 2)


@app.context_processor
def inject_carrito_count():
    carrito = session.get("carrito", [])
    return {"carrito_count": sum(item.get("cantidad", 0) for item in carrito)}


@app.route("/")
def index():
    return render_template("index.html", productos=productos, categorias=obtener_categorias())


@app.route("/categoria/<nombre_categoria>")
def filtrar_por_categoria(nombre_categoria):
    productos_filtrados = [p for p in productos if p["categoria"] == nombre_categoria]
    return render_template(
        "index.html",
        productos=productos_filtrados,
        categorias=obtener_categorias(),
        categoria_seleccionada=nombre_categoria,
    )


@app.route("/agregar_al_carrito/<int:producto_id>")
def agregar_al_carrito(producto_id):
    producto = next((p for p in productos if p["id"] == producto_id), None)
    if not producto:
        flash("Producto no encontrado.", "warning")
        return redirect(url_for("index"))

    carrito = session.setdefault("carrito", [])
    producto_en_carrito = next((item for item in carrito if item["id"] == producto_id), None)

    if producto_en_carrito:
        producto_en_carrito["cantidad"] = producto_en_carrito.get("cantidad", 0) + 1
    else:
        item = producto.copy()
        item["cantidad"] = 1
        carrito.append(item)

    session.modified = True
    flash(f'"{producto["nombre"]}" agregado al carrito.', "success")
    return redirect(url_for("index"))


@app.route("/actualizar_carrito", methods=["POST"])
def actualizar_carrito():
    if "carrito" not in session:
        return jsonify({"success": False, "error": "Carrito no existe"}), 400

    data = request.get_json(silent=True) or {}
    raw_id = data.get("producto_id")
    accion = data.get("accion")

    try:
        producto_id = int(raw_id)
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "ID de producto inválido"}), 400

    if accion not in {"incrementar", "decrementar", "eliminar"}:
        return jsonify({"success": False, "error": "Acción inválida"}), 400

    for index, item in enumerate(session["carrito"]):
        if item["id"] == producto_id:
            if accion == "incrementar":
                session["carrito"][index]["cantidad"] += 1
            elif accion == "decrementar":
                if session["carrito"][index]["cantidad"] > 1:
                    session["carrito"][index]["cantidad"] -= 1
                else:
                    session["carrito"].pop(index)
            elif accion == "eliminar":
                session["carrito"].pop(index)

            session.modified = True
            return jsonify({
                "success": True,
                "carrito_count": sum(i["cantidad"] for i in session["carrito"]),
                "total": calcular_total(),
            })

    return jsonify({"success": False, "error": "Producto no encontrado"}), 404


@app.route("/carrito")
def ver_carrito():
    carrito = session.get("carrito", [])
    total = calcular_total()
    return render_template("carrito.html", carrito=carrito, total=total)


@app.route("/checkout", methods=["POST"])
def checkout():
    carrito = session.get("carrito", [])
    if not carrito:
        flash("Tu carrito está vacío. Agrega productos antes de finalizar la compra.", "warning")
        return redirect(url_for("ver_carrito"))

    total = calcular_total()
    cantidad_items = sum(item.get("cantidad", 0) for item in carrito)
    session["carrito"] = []
    session.modified = True
    flash(
        f"Compra simulada exitosa: {cantidad_items} producto(s) por un total de ${total:.2f}. ¡Gracias por tu compra!",
        "success",
    )
    return redirect(url_for("ver_carrito"))


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
