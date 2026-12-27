from services.cantidades import cantidad as validar_cantidad
from decimal import Decimal, InvalidOperation
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import Producto, Categoria
from permissions import roles_requeridos

productos = Blueprint(
    "productos",
    __name__,
    url_prefix="/api/productos"
)


def serializar(producto):
    datos = {
        "id": producto.id,
        "codigo": producto.codigo,
        "nombre": producto.nombre,
        "descripcion": producto.descripcion,
        "precio_venta": str(producto.precio_venta),
        "stock": float(producto.stock),
        "unidad": producto.unidad,
        "stock_minimo": float(producto.stock_minimo),
        "stock_bajo": producto.stock_bajo,
        "categoria_id": producto.categoria_id,
        "categoria": producto.categoria.nombre,
        "activo": producto.activo
    }

    # Solo el administrador puede consultar los costos
    if current_user.rol == "administrador":
        datos["precio_compra"] = str(producto.precio_compra)

    return datos


def validar_datos(datos):
    if not isinstance(datos, dict):
        return None

    codigo = datos.get("codigo")
    nombre = datos.get("nombre")
    descripcion = datos.get("descripcion", "")
    categoria_id = datos.get("categoria_id")
    stock_minimo = datos.get("stock_minimo", 5)

    if not all(isinstance(v, str) for v in (
        codigo, nombre, descripcion
    )):
        return None

    codigo = codigo.strip().upper()
    nombre = nombre.strip()
    descripcion = descripcion.strip()

    if not codigo or len(codigo) > 50:
        return None

    if not nombre or len(nombre) > 150:
        return None

    if type(categoria_id) is not int or categoria_id <= 0:
        return None

    try:
        stock_minimo = validar_cantidad(stock_minimo, cero=True)
    except ValueError:
        return None
    unidad = datos.get("unidad", "unidad")
    if unidad not in ("unidad", "libra", "paquete", "caja", "kg", "litro"):
        return None

    # Usamos Decimal para evitar errores con los precios
    try:
        precio_compra = Decimal(str(datos.get("precio_compra")))
        precio_venta = Decimal(str(datos.get("precio_venta")))

        for precio in (precio_compra, precio_venta):
            if not precio.is_finite():
                return None

            if precio < 0 or precio > Decimal("9999999999.99"):
                return None

            if precio != precio.quantize(Decimal("0.01")):
                return None

    except (InvalidOperation, ValueError, TypeError):
        return None

    return {
        "codigo": codigo,
        "unidad": unidad,
        "nombre": nombre,
        "descripcion": descripcion,
        "categoria_id": categoria_id,
        "stock_minimo": stock_minimo,
        "precio_compra": precio_compra,
        "precio_venta": precio_venta
    }


@productos.get("")
@login_required
def listar():
    consulta = select(Producto).order_by(Producto.nombre)

    if request.args.get("todos") != "true":
        consulta = consulta.where(Producto.activo.is_(True))

    busqueda = request.args.get("buscar", "").strip()

    # Buscamos productos por nombre o codigo
    if busqueda:
        consulta = consulta.where(
            or_(
                Producto.nombre.icontains(busqueda, autoescape=True),
                Producto.codigo.icontains(busqueda, autoescape=True)
            )
        )

    categoria_id = request.args.get("categoria_id", type=int)

    if categoria_id is not None:
        consulta = consulta.where(
            Producto.categoria_id == categoria_id
        )

    if request.args.get("stock_bajo") == "true":
        consulta = consulta.where(
            Producto.stock <= Producto.stock_minimo
        )

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(p) for p in registros])


@productos.get("/<int:producto_id>")
@login_required
def obtener(producto_id):
    producto = db.session.get(Producto, producto_id)

    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    return jsonify(serializar(producto))


@productos.post("")
@roles_requeridos("administrador")
def crear():
    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    categoria = db.session.get(Categoria, datos["categoria_id"])

    if not categoria or not categoria.activa:
        return jsonify({"error": "Categoria no disponible"}), 400

    existe = db.session.scalar(
        select(Producto).where(
            Producto.codigo == datos["codigo"]
        )
    )

    if existe:
        return jsonify({"error": "El codigo ya existe"}), 409

    # Las existencias se ingresaran mediante movimientos de inventario
    producto = Producto(**datos, stock=0)

    try:
        db.session.add(producto)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo registrar el producto"}), 409

    return jsonify(serializar(producto)), 201


@productos.put("/<int:producto_id>")
@roles_requeridos("administrador")
def actualizar(producto_id):
    producto = db.session.get(Producto, producto_id)

    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    categoria = db.session.get(Categoria, datos["categoria_id"])

    if not categoria or not categoria.activa:
        return jsonify({"error": "Categoria no disponible"}), 400

    existe = db.session.scalar(
        select(Producto).where(
            Producto.codigo == datos["codigo"],
            Producto.id != producto_id
        )
    )

    if existe:
        return jsonify({"error": "El codigo ya existe"}), 409

    for campo, valor in datos.items():
        setattr(producto, campo, valor)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo actualizar el producto"}), 409

    return jsonify(serializar(producto))


@productos.delete("/<int:producto_id>")
@roles_requeridos("administrador")
def desactivar(producto_id):
    producto = db.session.get(Producto, producto_id)

    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    # Conservamos el producto para no perder su historial
    producto.activo = False
    db.session.commit()

    return jsonify({"mensaje": "Producto desactivado"})


@productos.patch("/<int:producto_id>/activar")
@roles_requeridos("administrador")
def activar(producto_id):
    producto = db.session.get(Producto, producto_id)

    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    if not producto.categoria.activa:
        return jsonify({"error": "La categoria esta desactivada"}), 409

    producto.activo = True
    db.session.commit()

    return jsonify(serializar(producto))
