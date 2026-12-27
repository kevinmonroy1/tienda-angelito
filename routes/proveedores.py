from flask import Blueprint, jsonify, request
from sqlalchemy import select, or_
from extensions import db
from models import Proveedor
from permissions import roles_requeridos

proveedores = Blueprint(
    "proveedores",
    __name__,
    url_prefix="/api/proveedores"
)


def serializar(proveedor):
    return {
        "id": proveedor.id,
        "nombre": proveedor.nombre,
        "nit": proveedor.nit,
        "contacto": proveedor.contacto,
        "telefono": proveedor.telefono,
        "correo": proveedor.correo,
        "direccion": proveedor.direccion,
        "activo": proveedor.activo
    }


def validar_datos(datos):
    if not isinstance(datos, dict):
        return None

    campos = {
        "nombre": 150,
        "nit": 20,
        "contacto": 100,
        "telefono": 25,
        "correo": 150,
        "direccion": 1000
    }

    resultado = {}

    for campo, limite in campos.items():
        valor = datos.get(campo, "")

        if not isinstance(valor, str):
            return None

        valor = valor.strip()

        if len(valor) > limite:
            return None

        resultado[campo] = valor

    if not resultado["nombre"]:
        return None

    return resultado


@proveedores.get("")
@roles_requeridos("administrador")
def listar():
    consulta = select(Proveedor).order_by(Proveedor.nombre)

    if request.args.get("todos") != "true":
        consulta = consulta.where(Proveedor.activo.is_(True))

    buscar = request.args.get("buscar", "").strip()

    if buscar:
        consulta = consulta.where(
            or_(
                Proveedor.nombre.icontains(buscar, autoescape=True),
                Proveedor.nit.icontains(buscar, autoescape=True)
            )
        )

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(p) for p in registros])


@proveedores.get("/<int:proveedor_id>")
@roles_requeridos("administrador")
def obtener(proveedor_id):
    proveedor = db.session.get(Proveedor, proveedor_id)

    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    return jsonify(serializar(proveedor))


@proveedores.post("")
@roles_requeridos("administrador")
def crear():
    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    proveedor = Proveedor(**datos)

    db.session.add(proveedor)
    db.session.commit()

    return jsonify(serializar(proveedor)), 201


@proveedores.put("/<int:proveedor_id>")
@roles_requeridos("administrador")
def actualizar(proveedor_id):
    proveedor = db.session.get(Proveedor, proveedor_id)

    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    datos = validar_datos(request.get_json(silent=True))

    if datos is None:
        return jsonify({"error": "Datos invalidos"}), 400

    for campo, valor in datos.items():
        setattr(proveedor, campo, valor)

    db.session.commit()

    return jsonify(serializar(proveedor))


@proveedores.delete("/<int:proveedor_id>")
@roles_requeridos("administrador")
def desactivar(proveedor_id):
    proveedor = db.session.get(Proveedor, proveedor_id)

    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    # Conservamos el proveedor para mantener el historial de compras
    proveedor.activo = False
    db.session.commit()

    return jsonify({"mensaje": "Proveedor desactivado"})


@proveedores.patch("/<int:proveedor_id>/activar")
@roles_requeridos("administrador")
def activar(proveedor_id):
    proveedor = db.session.get(Proveedor, proveedor_id)

    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    proveedor.activo = True
    db.session.commit()

    return jsonify(serializar(proveedor))


@proveedores.post('/rapido')
@roles_requeridos('administrador')
def rapido():
    from sqlalchemy import func, text
    from sqlalchemy.exc import SQLAlchemyError
    datos = validar_datos(request.get_json(silent=True))
    if not datos or not datos['telefono']:
        return jsonify(error='Nombre y telefono obligatorios'),400
    try:
        db.session.execute(text('SELECT pg_advisory_xact_lock(728412)'))
        existente = db.session.scalar(select(Proveedor).where(func.lower(func.trim(Proveedor.nombre)) == datos['nombre'].lower()).order_by(Proveedor.id).limit(1))
        if existente:
            return jsonify(error='Ya existe un proveedor con ese nombre. Seleccionalo o activalo.'),409
        p = Proveedor(**datos)
        db.session.add(p); db.session.commit()
        return jsonify(serializar(p)),201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(error='No se pudo registrar el proveedor'),500
