from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Usuario
from permissions import roles_requeridos

usuarios = Blueprint(
    'usuarios',
    __name__,
    url_prefix='/api/usuarios'
)


def serializar(u):
    return dict(
        id=u.id,
        nombre=u.nombre,
        username=u.username,
        rol=u.rol,
        activo=u.activo
    )


@usuarios.get('')
@roles_requeridos('administrador')
def listar():
    registros = db.session.scalars(
        select(Usuario).order_by(Usuario.id)
    )

    return jsonify([serializar(u) for u in registros])


@usuarios.post('')
@roles_requeridos('administrador')
def crear():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify(error='Datos invalidos'), 400

    nombre, username, password = (
        datos.get(k)
        for k in ('nombre', 'username', 'password')
    )

    if not all(
        isinstance(v, str)
        for v in (nombre, username, password)
    ):
        return jsonify(error='Datos invalidos'), 400

    nombre = nombre.strip()
    username = username.strip().lower()

    if (
        not 1 <= len(nombre) <= 100
        or not 1 <= len(username) <= 50
        or not 1 <= len(password) <= 128
    ):
        return jsonify(
            error='Nombre y usuario obligatorios; contraseña de 1 a 128 caracteres'
        ), 400

    try:
        existente = db.session.scalar(
            select(Usuario).where(
                Usuario.username == username
            )
        )

        if existente:
            return jsonify(error='Usuario existente'), 409

        u = Usuario(
            nombre=nombre,
            username=username,
            rol='vendedor',
            activo=True
        )

        u.establecer_password(password)

        db.session.add(u)
        db.session.commit()

        return jsonify(serializar(u)), 201

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Error al crear usuario')

        return jsonify(
            error='No se pudo crear el usuario'
        ), 400


@usuarios.patch('/<int:usuario_id>/estado')
@roles_requeridos('administrador')
def estado(usuario_id):
    datos = request.get_json(silent=True)

    if (
        not isinstance(datos, dict)
        or type(datos.get('activo')) is not bool
    ):
        return jsonify(error='Estado invalido'), 400

    try:
        u = db.session.scalar(
            select(Usuario)
            .where(Usuario.id == usuario_id)
            .with_for_update()
        )

        if not u:
            return jsonify(error='Usuario no encontrado'), 404

        if u.rol != 'vendedor' or u.id == current_user.id:
            return jsonify(
                error='Solo se permite modificar cuentas de vendedores'
            ), 403

        u.activo = datos['activo']

        db.session.commit()

        return jsonify(serializar(u))

    except SQLAlchemyError:
        db.session.rollback()

        return jsonify(
            error='No se pudo modificar el usuario'
        ), 500