"""Aplicación web TechStore con autenticación, roles (admin/cliente) y SQLite."""

import os
import sqlite3
import uuid
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import database as db

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
CUPONES_VALIDOS = {"PROMO10": 0.10}
IMAGENES_CATALOGO = [
    ("images/laptop.png", "Laptop Gamer"),
    ("images/telefono.png", "Smartphone"),
    ("images/tablet.png", "Tablet"),
    ("images/auriculares.png", "Auriculares"),
    ("images/smartwatch.png", "Smartwatch"),
    ("images/teclado.png", "Teclado"),
    ("images/mouse.png", "Mouse"),
    ("images/monitor.png", "Monitor"),
    ("images/altavoz.png", "Altavoz"),
    ("images/cargador.png", "Cargador"),
]
BADGES_DISPONIBLES = ("", "Nuevo", "Más vendido", "Oferta")
CATEGORIAS_SUGERIDAS = ("Tecnología", "Audio", "Periféricos", "Accesorios")


def _extension_permitida(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _is_safe_next_url(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


def _is_api_request() -> bool:
    return request.path.startswith("/api/") or request.path == "/actualizar_carrito"


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(24),
        DATABASE=os.path.join(BASE_DIR, "instance", "tienda.db"),
        UPLOAD_FOLDER=os.path.join(BASE_DIR, "static", "uploads"),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,  # 2 MB
        ENVIO_GRATIS_MINIMO=200.0,
        COSTO_ENVIO=15.0,
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_db(app.config["DATABASE"])

    def _get_db_path() -> str:
        return app.config["DATABASE"]

    def _get_current_user():
        user_id = session.get("user_id")
        if not user_id:
            return None
        user = db.obtener_usuario_por_id(_get_db_path(), user_id)
        if user is None:
            session.pop("user_id", None)
        return user

    def _build_cart_summary() -> dict:
        """Sincroniza el carrito de sesión con precios/stock reales de SQLite."""
        raw_cart = session.get("carrito", {})
        if isinstance(raw_cart, list):
            # Compatibilidad defensiva si existiera un carrito en formato antiguo
            raw_cart = {str(item["id"]): int(item.get("cantidad", 1)) for item in raw_cart}
            session["carrito"] = raw_cart
            session.modified = True

        items = []
        cleaned_cart = {}
        subtotal = 0.0
        total_unidades = 0

        for raw_id, qty in raw_cart.items():
            try:
                prod_id = int(raw_id)
                qty = int(qty)
            except (TypeError, ValueError):
                continue
            if qty <= 0:
                continue

            producto = db.obtener_producto(_get_db_path(), prod_id, solo_activos=True)
            if producto is None or producto["stock"] <= 0:
                continue

            cantidad_valida = min(qty, producto["stock"])
            cleaned_cart[str(prod_id)] = cantidad_valida
            linea = round(producto["precio"] * cantidad_valida, 2)
            subtotal += linea
            total_unidades += cantidad_valida

            items.append(
                {
                    "id": producto["id"],
                    "nombre": producto["nombre"],
                    "categoria": producto["categoria"],
                    "precio": producto["precio"],
                    "stock": producto["stock"],
                    "imagen": producto["imagen"],
                    "cantidad": cantidad_valida,
                    "subtotal": linea,
                }
            )

        if cleaned_cart != raw_cart:
            session["carrito"] = cleaned_cart
            session.modified = True

        subtotal = round(subtotal, 2)
        cupon = session.get("cupon", "").upper()
        porcentaje_desc = CUPONES_VALIDOS.get(cupon, 0.0)
        if not porcentaje_desc:
            cupon = ""
            if "cupon" in session:
                session.pop("cupon", None)
                session.modified = True

        descuento = round(subtotal * porcentaje_desc, 2)
        base_envio = max(0.0, subtotal - descuento)
        minimo_gratis = float(app.config["ENVIO_GRATIS_MINIMO"])
        if subtotal == 0:
            envio = 0.0
            faltante_gratis = minimo_gratis
            progreso_gratis = 0
        elif base_envio >= minimo_gratis:
            envio = 0.0
            faltante_gratis = 0.0
            progreso_gratis = 100
        else:
            envio = float(app.config["COSTO_ENVIO"])
            faltante_gratis = round(minimo_gratis - base_envio, 2)
            progreso_gratis = min(99, int((base_envio / minimo_gratis) * 100))

        total = round(base_envio + envio, 2)

        return {
            "items": items,
            "carrito_count": total_unidades,
            "subtotal": subtotal,
            "cupon": cupon,
            "descuento": descuento,
            "envio": envio,
            "total": total,
            "faltante_envio_gratis": faltante_gratis,
            "progreso_envio_gratis": progreso_gratis,
        }

    # -------------------- Decoradores RBAC --------------------

    def login_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = _get_current_user()
            if user is None:
                if _is_api_request():
                    return jsonify({"success": False, "error": "Debes iniciar sesión."}), 401
                flash("Inicia sesión para continuar.", "warning")
                return redirect(url_for("login", next=request.path))
            return fn(*args, **kwargs)

        return wrapper

    def role_required(*roles):
        def decorator(fn):
            @wraps(fn)
            def wrapper(*args, **kwargs):
                user = _get_current_user()
                if user is None:
                    if _is_api_request():
                        return jsonify({"success": False, "error": "Debes iniciar sesión."}), 401
                    flash("Inicia sesión para acceder a esta sección.", "warning")
                    return redirect(url_for("login", next=request.path))
                if user["rol"] not in roles:
                    msg = "No tienes permisos para acceder a esta sección con tu rol actual."
                    if _is_api_request():
                        return jsonify({"success": False, "error": msg}), 403
                    return render_template("errors/403.html", mensaje=msg, roles_requeridos=roles), 403
                return fn(*args, **kwargs)

            return wrapper

        return decorator

    def customer_or_guest_only(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = _get_current_user()
            if user is not None and user["rol"] == "admin":
                msg = "Las cuentas de Administrador no pueden comprar productos. Usa una cuenta Cliente para realizar pedidos."
                if _is_api_request():
                    return jsonify({"success": False, "error": msg}), 403
                return render_template("errors/403.html", mensaje=msg, roles_requeridos=("cliente",)), 403
            return fn(*args, **kwargs)

        return wrapper

    # -------------------- Contexto global y errores --------------------

    @app.context_processor
    def inject_globals():
        user = _get_current_user()
        carrito_count = 0
        if user is None or user["rol"] != "admin":
            raw_cart = session.get("carrito", {})
            if isinstance(raw_cart, dict):
                carrito_count = sum(int(v) for v in raw_cart.values() if isinstance(v, int) or str(v).isdigit())
        return {
            "current_user": user,
            "carrito_count": carrito_count,
            "categorias_nav": db.listar_categorias(_get_db_path(), solo_activos=True),
            "envio_gratis_minimo": app.config["ENVIO_GRATIS_MINIMO"],
        }

    @app.errorhandler(413)
    def file_too_large(_err):
        flash("La imagen supera el tamaño máximo permitido (2 MB).", "danger")
        return redirect(request.referrer or url_for("admin_dashboard"))

    # -------------------- Helpers de formulario --------------------

    def _parse_product_form(imagen_actual: str = "images/laptop.png") -> tuple[dict | None, str | None]:
        nombre = request.form.get("nombre", "").strip()
        categoria = request.form.get("categoria", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        specs = request.form.get("specs", "").strip()
        badge = request.form.get("badge", "").strip()
        activo = request.form.get("activo") == "1"

        if not nombre or not categoria:
            return None, "El nombre y la categoría son obligatorios."

        try:
            precio = round(float(request.form.get("precio", "")), 2)
        except ValueError:
            return None, "El precio debe ser un número válido."
        if precio < 0:
            return None, "El precio no puede ser negativo."

        precio_anterior_raw = request.form.get("precio_anterior", "").strip()
        precio_anterior = None
        if precio_anterior_raw:
            try:
                precio_anterior = round(float(precio_anterior_raw), 2)
            except ValueError:
                return None, "El precio anterior debe ser un número válido."
            if precio_anterior <= precio:
                return None, "El precio anterior debe ser mayor que el precio actual."

        try:
            stock = int(request.form.get("stock", "0"))
        except ValueError:
            return None, "El stock debe ser un número entero."
        if stock < 0:
            return None, "El stock no puede ser negativo."

        try:
            rating = float(request.form.get("rating", "4.7"))
            rating = max(1.0, min(5.0, round(rating, 1)))
        except ValueError:
            rating = 4.7

        if badge not in BADGES_DISPONIBLES:
            badge = ""

        imagen = request.form.get("imagen_preset", "").strip() or imagen_actual
        archivo = request.files.get("imagen_file")
        if archivo and archivo.filename:
            if not _extension_permitida(archivo.filename):
                return None, "Formato de imagen no permitido. Usa PNG, JPG, JPEG o WEBP."
            safe_name = secure_filename(archivo.filename)
            unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
            archivo.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
            imagen = f"uploads/{unique_name}"

        return {
            "nombre": nombre,
            "categoria": categoria,
            "precio": precio,
            "precio_anterior": precio_anterior,
            "stock": stock,
            "badge": badge,
            "rating": rating,
            "descripcion": descripcion,
            "specs": specs,
            "imagen": imagen,
            "activo": activo,
        }, None

    # -------------------- Rutas públicas / Catálogo --------------------

    @app.route("/")
    def index():
        q = request.args.get("q", "").strip()
        categoria = request.args.get("categoria", "").strip()
        orden = request.args.get("orden", "relevancia").strip()
        productos = db.listar_productos(
            _get_db_path(),
            q=q,
            categoria=categoria,
            orden=orden,
            solo_activos=True,
        )
        categorias = db.listar_categorias(_get_db_path(), solo_activos=True)
        return render_template(
            "index.html",
            productos=productos,
            categorias=categorias,
            categoria_seleccionada=categoria,
            q=q,
            orden=orden,
        )

    @app.route("/categoria/<nombre_categoria>")
    def filtrar_por_categoria(nombre_categoria):
        q = request.args.get("q", "").strip()
        orden = request.args.get("orden", "relevancia").strip()
        productos = db.listar_productos(
            _get_db_path(),
            q=q,
            categoria=nombre_categoria,
            orden=orden,
            solo_activos=True,
        )
        categorias = db.listar_categorias(_get_db_path(), solo_activos=True)
        return render_template(
            "index.html",
            productos=productos,
            categorias=categorias,
            categoria_seleccionada=nombre_categoria,
            q=q,
            orden=orden,
        )

    @app.route("/api/productos/<int:producto_id>")
    def api_producto_detalle(producto_id):
        producto = db.obtener_producto(_get_db_path(), producto_id, solo_activos=True)
        if producto is None:
            return jsonify({"success": False, "error": "Producto no encontrado"}), 404
        specs_list = [s.strip() for s in producto["specs"].split("|") if s.strip()]
        return jsonify(
            {
                "success": True,
                "producto": {
                    **producto,
                    "specs_list": specs_list,
                    "imagen_url": url_for("static", filename=producto["imagen"]),
                },
            }
        )

    # -------------------- Autenticación --------------------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if _get_current_user() is not None and request.method == "GET":
            user = _get_current_user()
            return redirect(url_for("admin_dashboard") if user["rol"] == "admin" else url_for("index"))

        next_url = request.args.get("next") or request.form.get("next", "")
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = db.obtener_usuario_por_email(_get_db_path(), email)

            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Correo o contraseña incorrectos.", "danger")
                return render_template("login.html", email=email, next_url=next_url), 401

            session["user_id"] = user["id"]
            if user["rol"] == "admin":
                # Separación estricta de roles: el admin no conserva carrito de compras
                session.pop("carrito", None)
                session.pop("cupon", None)
                flash(f"Bienvenido, {user['nombre']} (modo Administrador).", "success")
                return redirect(url_for("admin_dashboard"))

            flash(f"¡Hola, {user['nombre']}!", "success")
            if _is_safe_next_url(next_url):
                return redirect(next_url)
            return redirect(url_for("index"))

        return render_template("login.html", email="", next_url=next_url)

    @app.route("/registro", methods=["GET", "POST"])
    def registro():
        if request.method == "POST":
            nombre = request.form.get("nombre", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")

            if not nombre or not email or not password:
                flash("Todos los campos son obligatorios.", "danger")
                return render_template("registro.html", nombre=nombre, email=email), 400
            if len(password) < 6:
                flash("La contraseña debe tener al menos 6 caracteres.", "danger")
                return render_template("registro.html", nombre=nombre, email=email), 400
            if password != confirm:
                flash("Las contraseñas no coinciden.", "danger")
                return render_template("registro.html", nombre=nombre, email=email), 400

            try:
                # Siempre crea rol 'cliente' para impedir escalación de privilegios
                user_id = db.crear_usuario(
                    _get_db_path(),
                    nombre=nombre,
                    email=email,
                    password_hash=generate_password_hash(password),
                    rol="cliente",
                )
            except sqlite3.IntegrityError:
                flash("Ya existe una cuenta registrada con ese correo.", "warning")
                return render_template("registro.html", nombre=nombre, email=email), 409

            session["user_id"] = user_id
            flash("Cuenta de cliente creada correctamente. ¡Bienvenido!", "success")
            return redirect(url_for("index"))

        return render_template("registro.html", nombre="", email="")

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("Sesión cerrada correctamente.", "info")
        return redirect(url_for("index"))

    # -------------------- Carrito y compras (solo Visitante/Cliente) --------------------

    def _add_product_to_cart(producto_id: int) -> tuple[bool, str, dict | None]:
        producto = db.obtener_producto(_get_db_path(), producto_id, solo_activos=True)
        if producto is None:
            return False, "Producto no encontrado.", None
        if producto["stock"] <= 0:
            return False, f'"{producto["nombre"]}" está agotado.', None

        carrito = session.get("carrito", {})
        if not isinstance(carrito, dict):
            carrito = {}
        key = str(producto_id)
        actual = int(carrito.get(key, 0))
        if actual >= producto["stock"]:
            return (
                False,
                f'Alcanzaste el stock máximo disponible ({producto["stock"]}) de "{producto["nombre"]}".',
                producto,
            )

        carrito[key] = actual + 1
        session["carrito"] = carrito
        session.modified = True
        return True, f'"{producto["nombre"]}" agregado al carrito.', producto

    @app.route("/agregar_al_carrito/<int:producto_id>")
    @customer_or_guest_only
    def agregar_al_carrito(producto_id):
        ok, msg, _ = _add_product_to_cart(producto_id)
        flash(msg, "success" if ok else "warning")
        return redirect(request.referrer or url_for("index"))

    @app.route("/api/carrito/agregar", methods=["POST"])
    @customer_or_guest_only
    def api_agregar_carrito():
        data = request.get_json(silent=True) or {}
        try:
            producto_id = int(data.get("producto_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "ID de producto inválido."}), 400

        ok, msg, producto = _add_product_to_cart(producto_id)
        if not ok:
            status = 404 if producto is None else 400
            return jsonify({"success": False, "error": msg}), status

        summary = _build_cart_summary()
        return jsonify(
            {
                "success": True,
                "mensaje": msg,
                "producto": producto["nombre"],
                "carrito_count": summary["carrito_count"],
                "total": summary["total"],
            }
        )

    @app.route("/actualizar_carrito", methods=["POST"])
    @customer_or_guest_only
    def actualizar_carrito():
        data = request.get_json(silent=True) or {}
        try:
            producto_id = int(data.get("producto_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "ID de producto inválido."}), 400

        accion = data.get("accion")
        if accion not in {"incrementar", "decrementar", "eliminar"}:
            return jsonify({"success": False, "error": "Acción inválida."}), 400

        carrito = session.get("carrito", {})
        if not isinstance(carrito, dict) or str(producto_id) not in carrito:
            return jsonify({"success": False, "error": "Producto no encontrado en el carrito."}), 404

        key = str(producto_id)
        if accion == "incrementar":
            producto = db.obtener_producto(_get_db_path(), producto_id, solo_activos=True)
            if producto is None:
                carrito.pop(key, None)
                session["carrito"] = carrito
                session.modified = True
                return jsonify({"success": False, "error": "Producto no disponible."}), 404
            if carrito[key] >= producto["stock"]:
                return (
                    jsonify(
                        {
                            "success": False,
                            "error": f"Stock máximo disponible: {producto['stock']} unidad(es).",
                        }
                    ),
                    400,
                )
            carrito[key] += 1
        elif accion == "decrementar":
            if carrito[key] > 1:
                carrito[key] -= 1
            else:
                carrito.pop(key, None)
        elif accion == "eliminar":
            carrito.pop(key, None)

        session["carrito"] = carrito
        session.modified = True
        summary = _build_cart_summary()
        item_actual = next((i for i in summary["items"] if i["id"] == producto_id), None)

        return jsonify(
            {
                "success": True,
                "carrito_count": summary["carrito_count"],
                "item_cantidad": item_actual["cantidad"] if item_actual else 0,
                "item_subtotal": item_actual["subtotal"] if item_actual else 0.0,
                "subtotal": summary["subtotal"],
                "descuento": summary["descuento"],
                "envio": summary["envio"],
                "total": summary["total"],
                "cupon": summary["cupon"],
                "faltante_envio_gratis": summary["faltante_envio_gratis"],
                "progreso_envio_gratis": summary["progreso_envio_gratis"],
            }
        )

    @app.route("/api/carrito/cupon", methods=["POST"])
    @customer_or_guest_only
    def api_aplicar_cupon():
        data = request.get_json(silent=True) or {}
        codigo = str(data.get("cupon", "")).strip().upper()
        if not codigo:
            session.pop("cupon", None)
            session.modified = True
            return jsonify({"success": True, "mensaje": "Cupón eliminado.", **_build_cart_summary()})

        if codigo not in CUPONES_VALIDOS:
            return jsonify({"success": False, "error": "Cupón no válido. Prueba con PROMO10."}), 400

        session["cupon"] = codigo
        session.modified = True
        pct = int(CUPONES_VALIDOS[codigo] * 100)
        return jsonify(
            {
                "success": True,
                "mensaje": f"Cupón {codigo} aplicado ({pct}% de descuento).",
                **_build_cart_summary(),
            }
        )

    @app.route("/carrito")
    @customer_or_guest_only
    def ver_carrito():
        summary = _build_cart_summary()
        return render_template("carrito.html", **summary)

    @app.route("/checkout", methods=["POST"])
    @customer_or_guest_only
    def checkout():
        user = _get_current_user()
        if user is None:
            flash("Inicia sesión como cliente para finalizar tu compra (tu carrito se conserva).", "info")
            return redirect(url_for("login", next=url_for("ver_carrito")))

        summary = _build_cart_summary()
        if not summary["items"]:
            flash("Tu carrito está vacío. Agrega productos antes de finalizar la compra.", "warning")
            return redirect(url_for("ver_carrito"))

        try:
            pedido = db.crear_pedido(
                _get_db_path(),
                usuario_id=user["id"],
                items=summary["items"],
                subtotal=summary["subtotal"],
                descuento=summary["descuento"],
                envio=summary["envio"],
                total=summary["total"],
                cupon=summary["cupon"],
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("ver_carrito"))

        session.pop("carrito", None)
        session.pop("cupon", None)
        session.modified = True
        flash(
            f"¡Compra confirmada! Pedido {pedido['codigo']} por ${summary['total']:.2f}.",
            "success",
        )
        return redirect(url_for("mis_pedidos"))

    @app.route("/mis-pedidos")
    @role_required("cliente")
    def mis_pedidos():
        user = _get_current_user()
        pedidos = db.listar_pedidos_usuario(_get_db_path(), user["id"])
        return render_template("mis_pedidos.html", pedidos=pedidos)

    # -------------------- Panel de Dueño / Administrador --------------------

    @app.route("/admin")
    @role_required("admin")
    def admin_dashboard():
        kpis = db.obtener_kpis_admin(_get_db_path())
        productos = db.listar_productos(_get_db_path(), solo_activos=False)
        pedidos = db.listar_todos_los_pedidos(_get_db_path())
        return render_template(
            "admin/dashboard.html",
            kpis=kpis,
            productos=productos,
            pedidos=pedidos,
            estados_pedido=db.ESTADOS_PEDIDO_VALIDOS,
        )

    @app.route("/admin/productos/nuevo", methods=["GET", "POST"])
    @role_required("admin")
    def admin_nuevo_producto():
        if request.method == "POST":
            data, error = _parse_product_form()
            if error:
                flash(error, "danger")
                return render_template(
                    "admin/producto_form.html",
                    modo="nuevo",
                    producto=request.form,
                    imagenes_catalogo=IMAGENES_CATALOGO,
                    badges=BADGES_DISPONIBLES,
                    categorias_sugeridas=CATEGORIAS_SUGERIDAS,
                ), 400

            db.crear_producto(_get_db_path(), data)
            flash(f'Producto "{data["nombre"]}" publicado correctamente.', "success")
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "admin/producto_form.html",
            modo="nuevo",
            producto={"stock": 10, "rating": 4.8, "activo": 1, "imagen": "images/laptop.png"},
            imagenes_catalogo=IMAGENES_CATALOGO,
            badges=BADGES_DISPONIBLES,
            categorias_sugeridas=CATEGORIAS_SUGERIDAS,
        )

    @app.route("/admin/productos/<int:producto_id>/editar", methods=["GET", "POST"])
    @role_required("admin")
    def admin_editar_producto(producto_id):
        producto = db.obtener_producto(_get_db_path(), producto_id, solo_activos=False)
        if producto is None:
            flash("El producto solicitado no existe.", "warning")
            return redirect(url_for("admin_dashboard"))

        if request.method == "POST":
            data, error = _parse_product_form(imagen_actual=producto["imagen"])
            if error:
                flash(error, "danger")
                return render_template(
                    "admin/producto_form.html",
                    modo="editar",
                    producto={**producto, **request.form},
                    imagenes_catalogo=IMAGENES_CATALOGO,
                    badges=BADGES_DISPONIBLES,
                    categorias_sugeridas=CATEGORIAS_SUGERIDAS,
                ), 400

            db.actualizar_producto(_get_db_path(), producto_id, data)
            flash(f'Producto "{data["nombre"]}" actualizado correctamente.', "success")
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "admin/producto_form.html",
            modo="editar",
            producto=producto,
            imagenes_catalogo=IMAGENES_CATALOGO,
            badges=BADGES_DISPONIBLES,
            categorias_sugeridas=CATEGORIAS_SUGERIDAS,
        )

    @app.route("/admin/productos/<int:producto_id>/eliminar", methods=["POST"])
    @role_required("admin")
    def admin_eliminar_producto(producto_id):
        resultado = db.eliminar_o_archivar_producto(_get_db_path(), producto_id)
        if resultado == "deleted":
            flash("Producto eliminado definitivamente.", "success")
        elif resultado == "archived":
            flash(
                "El producto tiene pedidos históricos, por lo que fue archivado (oculto para clientes).",
                "info",
            )
        else:
            flash("Producto no encontrado.", "warning")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/pedidos/<int:pedido_id>/estado", methods=["POST"])
    @role_required("admin")
    def admin_estado_pedido(pedido_id):
        estado = request.form.get("estado", "").strip()
        if db.actualizar_estado_pedido(_get_db_path(), pedido_id, estado):
            flash(f"Estado del pedido actualizado a '{estado}'.", "success")
        else:
            flash("Estado inválido o pedido no encontrado.", "danger")
        return redirect(url_for("admin_dashboard"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
