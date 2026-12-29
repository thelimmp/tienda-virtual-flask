"""Capa de persistencia SQLite para TechStore (usuarios, productos y pedidos)."""

import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from werkzeug.security import generate_password_hash

from data.seed_productos import SEED_PRODUCTOS

ESTADOS_PEDIDO_VALIDOS = ("Pagado", "Enviado", "Entregado")
ORDENES_PRODUCTOS = {
    "relevancia": "p.id ASC",
    "precio_asc": "p.precio ASC, p.id ASC",
    "precio_desc": "p.precio DESC, p.id ASC",
    "rating": "p.rating DESC, p.id ASC",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK(rol IN ('admin', 'cliente')),
    creado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    precio REAL NOT NULL CHECK(precio >= 0),
    precio_anterior REAL,
    stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
    badge TEXT NOT NULL DEFAULT '',
    rating REAL NOT NULL DEFAULT 4.7,
    descripcion TEXT NOT NULL DEFAULT '',
    specs TEXT NOT NULL DEFAULT '',
    imagen TEXT NOT NULL DEFAULT 'images/laptop.png',
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    usuario_id INTEGER NOT NULL,
    subtotal REAL NOT NULL,
    descuento REAL NOT NULL DEFAULT 0.0,
    envio REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL,
    cupon TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT 'Pagado',
    creado_en TEXT NOT NULL,
    FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
);

CREATE TABLE IF NOT EXISTS pedido_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL,
    producto_id INTEGER,
    nombre_producto TEXT NOT NULL,
    precio_unitario REAL NOT NULL,
    cantidad INTEGER NOT NULL CHECK(cantidad > 0),
    FOREIGN KEY (pedido_id) REFERENCES pedidos (id) ON DELETE CASCADE,
    FOREIGN KEY (producto_id) REFERENCES productos (id) ON DELETE SET NULL
);
"""


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@contextmanager
def get_connection(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Crea tablas e inserta datos demo iniciales si la base está vacía."""
    parent = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent, exist_ok=True)

    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

        user_count = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        if user_count == 0:
            now = _now_iso()
            conn.executemany(
                "INSERT INTO usuarios (nombre, email, password_hash, rol, creado_en) VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        "Administrador TechStore",
                        "admin@techstore.demo",
                        generate_password_hash("Admin123!"),
                        "admin",
                        now,
                    ),
                    (
                        "Cliente Demo",
                        "cliente@techstore.demo",
                        generate_password_hash("Cliente123!"),
                        "cliente",
                        now,
                    ),
                ],
            )

        prod_count = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        if prod_count == 0:
            now = _now_iso()
            conn.executemany(
                """
                INSERT INTO productos
                    (nombre, categoria, precio, precio_anterior, stock, badge, rating, descripcion, specs, imagen, activo, creado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                [
                    (
                        p["nombre"],
                        p["categoria"],
                        p["precio"],
                        p["precio_anterior"],
                        p["stock"],
                        p["badge"],
                        p["rating"],
                        p["descripcion"],
                        p["specs"],
                        p["imagen"],
                        now,
                    )
                    for p in SEED_PRODUCTOS
                ],
            )


def _row_to_dict(row):
    return dict(row) if row is not None else None


# -------------------- Usuarios --------------------


def obtener_usuario_por_email(db_path: str, email: str):
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM usuarios WHERE lower(email) = lower(?)",
            (email.strip(),),
        ).fetchone()
    return _row_to_dict(row)


def obtener_usuario_por_id(db_path: str, user_id: int):
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, nombre, email, rol, creado_en FROM usuarios WHERE id = ?",
            (user_id,),
        ).fetchone()
    return _row_to_dict(row)


def crear_usuario(db_path: str, nombre: str, email: str, password_hash: str, rol: str = "cliente"):
    if rol not in ("admin", "cliente"):
        raise ValueError("Rol inválido")
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO usuarios (nombre, email, password_hash, rol, creado_en) VALUES (?, ?, ?, ?, ?)",
            (nombre.strip(), email.strip().lower(), password_hash, rol, _now_iso()),
        )
        return cur.lastrowid


# -------------------- Productos --------------------


def listar_categorias(db_path: str, solo_activos: bool = True) -> list[str]:
    query = "SELECT DISTINCT categoria FROM productos"
    if solo_activos:
        query += " WHERE activo = 1"
    query += " ORDER BY categoria ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(query).fetchall()
    return [r["categoria"] for r in rows]


def listar_productos(
    db_path: str,
    q: str = "",
    categoria: str = "",
    orden: str = "relevancia",
    solo_activos: bool = True,
) -> list[dict]:
    conditions = []
    params = []

    if solo_activos:
        conditions.append("p.activo = 1")
    if categoria:
        conditions.append("p.categoria = ?")
        params.append(categoria)
    if q:
        like = f"%{q.strip()}%"
        conditions.append("(p.nombre LIKE ? OR p.descripcion LIKE ? OR p.categoria LIKE ? OR p.specs LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    order_sql = ORDENES_PRODUCTOS.get(orden, ORDENES_PRODUCTOS["relevancia"])

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT p.* FROM productos p {where_sql} ORDER BY {order_sql}",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def obtener_producto(db_path: str, producto_id: int, solo_activos: bool = False):
    query = "SELECT * FROM productos WHERE id = ?"
    params = [producto_id]
    if solo_activos:
        query += " AND activo = 1"
    with get_connection(db_path) as conn:
        row = conn.execute(query, params).fetchone()
    return _row_to_dict(row)


def crear_producto(db_path: str, data: dict) -> int:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO productos
                (nombre, categoria, precio, precio_anterior, stock, badge, rating, descripcion, specs, imagen, activo, creado_en)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["nombre"],
                data["categoria"],
                data["precio"],
                data.get("precio_anterior"),
                data["stock"],
                data.get("badge", ""),
                data.get("rating", 4.7),
                data.get("descripcion", ""),
                data.get("specs", ""),
                data.get("imagen", "images/laptop.png"),
                1 if data.get("activo", True) else 0,
                _now_iso(),
            ),
        )
        return cur.lastrowid


def actualizar_producto(db_path: str, producto_id: int, data: dict) -> bool:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE productos
            SET nombre = ?, categoria = ?, precio = ?, precio_anterior = ?,
                stock = ?, badge = ?, rating = ?, descripcion = ?, specs = ?,
                imagen = ?, activo = ?
            WHERE id = ?
            """,
            (
                data["nombre"],
                data["categoria"],
                data["precio"],
                data.get("precio_anterior"),
                data["stock"],
                data.get("badge", ""),
                data.get("rating", 4.7),
                data.get("descripcion", ""),
                data.get("specs", ""),
                data.get("imagen", "images/laptop.png"),
                1 if data.get("activo", True) else 0,
                producto_id,
            ),
        )
        return cur.rowcount > 0


def eliminar_o_archivar_producto(db_path: str, producto_id: int) -> str:
    """Elimina el producto o lo archiva (activo=0) si tiene pedidos históricos."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM productos WHERE id = ?", (producto_id,)).fetchone()
        if row is None:
            return "not_found"

        ref_count = conn.execute(
            "SELECT COUNT(*) FROM pedido_items WHERE producto_id = ?",
            (producto_id,),
        ).fetchone()[0]

        if ref_count > 0:
            conn.execute("UPDATE productos SET activo = 0 WHERE id = ?", (producto_id,))
            return "archived"

        conn.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
        return "deleted"


# -------------------- Pedidos --------------------


def crear_pedido(
    db_path: str,
    usuario_id: int,
    items: list[dict],
    subtotal: float,
    descuento: float,
    envio: float,
    total: float,
    cupon: str = "",
) -> dict:
    """Valida stock y registra el pedido descontando stock de manera atómica."""
    with get_connection(db_path) as conn:
        for item in items:
            prod = conn.execute(
                "SELECT id, nombre, stock, activo FROM productos WHERE id = ?",
                (item["id"],),
            ).fetchone()
            if prod is None or prod["activo"] != 1:
                raise ValueError(f'El producto "{item["nombre"]}" ya no está disponible.')
            if prod["stock"] < item["cantidad"]:
                raise ValueError(
                    f'Stock insuficiente para "{prod["nombre"]}" (disponible: {prod["stock"]}).'
                )

        codigo = f"TS-{datetime.now().year}-{secrets.token_hex(2).upper()}"
        cur = conn.execute(
            """
            INSERT INTO pedidos
                (codigo, usuario_id, subtotal, descuento, envio, total, cupon, estado, creado_en)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Pagado', ?)
            """,
            (codigo, usuario_id, subtotal, descuento, envio, total, cupon, _now_iso()),
        )
        pedido_id = cur.lastrowid

        for item in items:
            conn.execute(
                """
                INSERT INTO pedido_items
                    (pedido_id, producto_id, nombre_producto, precio_unitario, cantidad)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pedido_id, item["id"], item["nombre"], item["precio"], item["cantidad"]),
            )
            conn.execute(
                "UPDATE productos SET stock = stock - ? WHERE id = ?",
                (item["cantidad"], item["id"]),
            )

        return {"id": pedido_id, "codigo": codigo}


def listar_pedidos_usuario(db_path: str, usuario_id: int) -> list[dict]:
    with get_connection(db_path) as conn:
        pedidos = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM pedidos WHERE usuario_id = ? ORDER BY id DESC",
                (usuario_id,),
            ).fetchall()
        ]
        for pedido in pedidos:
            pedido["items"] = [
                dict(i)
                for i in conn.execute(
                    "SELECT * FROM pedido_items WHERE pedido_id = ? ORDER BY id ASC",
                    (pedido["id"],),
                ).fetchall()
            ]
    return pedidos


def listar_todos_los_pedidos(db_path: str) -> list[dict]:
    with get_connection(db_path) as conn:
        pedidos = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.*, u.nombre AS cliente_nombre, u.email AS cliente_email
                FROM pedidos p
                JOIN usuarios u ON u.id = p.usuario_id
                ORDER BY p.id DESC
                """
            ).fetchall()
        ]
        for pedido in pedidos:
            pedido["items"] = [
                dict(i)
                for i in conn.execute(
                    "SELECT * FROM pedido_items WHERE pedido_id = ? ORDER BY id ASC",
                    (pedido["id"],),
                ).fetchall()
            ]
    return pedidos


def actualizar_estado_pedido(db_path: str, pedido_id: int, estado: str) -> bool:
    if estado not in ESTADOS_PEDIDO_VALIDOS:
        return False
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE pedidos SET estado = ? WHERE id = ?",
            (estado, pedido_id),
        )
        return cur.rowcount > 0


def obtener_kpis_admin(db_path: str) -> dict:
    with get_connection(db_path) as conn:
        prod_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_productos,
                SUM(CASE WHEN activo = 1 THEN 1 ELSE 0 END) AS productos_activos,
                COALESCE(SUM(CASE WHEN activo = 1 THEN stock ELSE 0 END), 0) AS stock_total,
                SUM(CASE WHEN activo = 1 AND stock <= 5 THEN 1 ELSE 0 END) AS stock_bajo
            FROM productos
            """
        ).fetchone()
        order_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_pedidos,
                COALESCE(SUM(total), 0.0) AS ingresos_totales
            FROM pedidos
            """
        ).fetchone()
    return {
        "total_productos": prod_stats["total_productos"] or 0,
        "productos_activos": prod_stats["productos_activos"] or 0,
        "stock_total": prod_stats["stock_total"] or 0,
        "stock_bajo": prod_stats["stock_bajo"] or 0,
        "total_pedidos": order_stats["total_pedidos"] or 0,
        "ingresos_totales": round(float(order_stats["ingresos_totales"] or 0.0), 2),
    }
