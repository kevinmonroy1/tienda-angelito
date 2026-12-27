from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Autoconsumo
from permissions import roles_requeridos
from services.inventario import (
    obtener_producto_bloqueado,
    registrar_movimiento,
    ErrorInventario
)

autoconsumos = Blueprint(
    "autoconsumos",
    __name__,
    url_prefix="/api/autoconsumos"
)


def serializar(registro):
    datos = {
        "id": registro.id,
        "producto_id": registro.producto_id,
        "producto": registro.producto.nombre,
        "usuario": registro.usuario.nombre,
        "cantidad": registro.cantidad,
        "responsable": registro.responsable,
        "motivo": registro.motivo,
        "fecha": registro.fecha.isoformat()
    }

    # Los costos solamente se muestran al administrador
    if current_user.rol == "administrador":
        datos["costo_unitario"] = str(registro.costo_unitario)
        datos["costo_total"] = str(registro.costo_total)

    return datos


def validar_datos(datos):
    if not isinstance(datos, dict):
        raise ValueError("Datos invalidos")

    producto_id = datos.get("producto_id")
    cantidad = datos.get("cantidad")
    responsable = datos.get("responsable")
    motivo = datos.get("motivo", "")

    if type(producto_id) is not int or not 0 < producto_id <= 2147483647:
        raise ValueError("Producto invalido")

    if type(cantidad) is not int or not 0 < cantidad <= 2147483647:
        raise ValueError("Cantidad invalida")

    if not isinstance(responsable, str):
        raise ValueError("Responsable invalido")

    if not isinstance(motivo, str):
        raise ValueError("Motivo invalido")

    responsable = responsable.strip()
    motivo = motivo.strip()

    if not responsable or len(responsable) > 100:
        raise ValueError("Debe ingresar un responsable valido")

    if len(motivo) > 250:
        raise ValueError("Motivo demasiado largo")

    return producto_id, cantidad, responsable, motivo


@autoconsumos.get("")
@roles_requeridos("administrador", "vendedor")
def listar():
    consulta = select(Autoconsumo).order_by(
        Autoconsumo.fecha.desc(),
        Autoconsumo.id.desc()
    )

    if current_user.rol == "vendedor":
        consulta = consulta.where(
            Autoconsumo.usuario_id == current_user.id
        )

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(r) for r in registros])


@autoconsumos.get("/<int:registro_id>")
@roles_requeridos("administrador", "vendedor")
def obtener(registro_id):
    registro = db.session.get(Autoconsumo, registro_id)

    if not registro:
        return jsonify({"error": "Registro no encontrado"}), 404

    if (
        current_user.rol == "vendedor"
        and registro.usuario_id != current_user.id
    ):
        return jsonify({"error": "Registro no encontrado"}), 404

    return jsonify(serializar(registro))


@autoconsumos.post("")
@roles_requeridos("administrador", "vendedor")
def crear():
    try:
        datos = validar_datos(request.get_json(silent=True))
        producto_id, cantidad, responsable, motivo = datos

        producto = obtener_producto_bloqueado(producto_id)

        if not producto.activo or not producto.categoria.activa:
            raise ErrorInventario("Producto no disponible")

        registro = Autoconsumo(
            producto_id=producto.id,
            usuario_id=current_user.id,
            cantidad=cantidad,
            costo_unitario=producto.precio_compra,
            responsable=responsable,
            motivo=motivo
        )

        db.session.add(registro)
        db.session.flush()

        # Descontamos las unidades sin generar una venta
        registrar_movimiento(
            producto=producto,
            usuario_id=current_user.id,
            tipo="autoconsumo",
            cantidad=cantidad,
            referencia_id=registro.id,
            observaciones=f"Autoconsumo: {responsable}"
        )

        db.session.commit()

    except (ValueError, ErrorInventario) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al registrar autoconsumo")
        return jsonify({
            "error": "No se pudo registrar el autoconsumo"
        }), 500

    return jsonify(serializar(registro)), 201
