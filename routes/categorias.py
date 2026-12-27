from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import Categoria
from permissions import roles_requeridos

categorias = Blueprint(
    "categorias",
    __name__,
    url_prefix="/api/categorias"
)


def serializar(categoria):
    return {
        "id": categoria.id,
        "nombre": categoria.nombre,
        "descripcion": categoria.descripcion,
        "activa": categoria.activa
    }


def validar_datos(datos):
    if not isinstance(datos, dict):
        return None

    nombre = datos.get("nombre")
    descripcion = datos.get("descripcion", "")

    if not isinstance(nombre, str) or not isinstance(descripcion, str):
        return None

    nombre = nombre.strip()
    descripcion = descripcion.strip()

    if not nombre or len(nombre) > 100 or len(descripcion) > 250:
        return None

    return nombre, descripcion


@categorias.get("")
@login_required
def listar():
    consulta = select(Categoria).order_by(Categoria.nombre)

    if request.args.get("todas") != "true":
        consulta = consulta.where(Categoria.activa.is_(True))

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(c) for c in registros])


@categorias.get("/<int:categoria_id>")
@login_required
def obtener(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)

    if not categoria:
        return jsonify({"error": "Categoria no encontrada"}), 404

    return jsonify(serializar(categoria))


@categorias.post("")
@roles_requeridos("administrador")
def crear():
    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    nombre, descripcion = datos

    # Verificamos que no exista una categoria con el mismo nombre
    existe = db.session.scalar(
        select(Categoria).where(
            func.lower(Categoria.nombre) == nombre.lower()
        )
    )

    if existe:
        return jsonify({"error": "La categoria ya existe"}), 409

    categoria = Categoria(
        nombre=nombre,
        descripcion=descripcion
    )

    try:
        db.session.add(categoria)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Categoria duplicada"}), 409

    return jsonify(serializar(categoria)), 201


@categorias.put("/<int:categoria_id>")
@roles_requeridos("administrador")
def actualizar(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)

    if not categoria:
        return jsonify({"error": "Categoria no encontrada"}), 404

    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    nombre, descripcion = datos

    existe = db.session.scalar(
        select(Categoria).where(
            func.lower(Categoria.nombre) == nombre.lower(),
            Categoria.id != categoria_id
        )
    )

    if existe:
        return jsonify({"error": "La categoria ya existe"}), 409

    categoria.nombre = nombre
    categoria.descripcion = descripcion

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Categoria duplicada"}), 409

    return jsonify(serializar(categoria))


@categorias.delete("/<int:categoria_id>")
@roles_requeridos("administrador")
def desactivar(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)

    if not categoria:
        return jsonify({"error": "Categoria no encontrada"}), 404

    # Desactivamos la categoria para conservar su historial
    categoria.activa = False
    db.session.commit()

    return jsonify({"mensaje": "Categoria desactivada"})


@categorias.patch("/<int:categoria_id>/activar")
@roles_requeridos("administrador")
def activar(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)

    if not categoria:
        return jsonify({"error": "Categoria no encontrada"}), 404

    categoria.activa = True
    db.session.commit()

    return jsonify(serializar(categoria))
