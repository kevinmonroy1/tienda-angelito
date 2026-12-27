from uuid import uuid4
from datetime import datetime, timezone
from services.cantidades import cantidad as validar_cantidad, moneda
from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Autoconsumo
from permissions import roles_requeridos
from services.jornada import exigir_jornada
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
        "grupo": registro.grupo,
        "estado": "anulada" if registro.anulado else "registrada",
        "motivo_anulacion": registro.motivo_anulacion,
        "jornada_id": registro.jornada_id,
        "producto_id": registro.producto_id,
        "producto": registro.producto.nombre,
        "usuario": registro.usuario.nombre,
        "cantidad": float(registro.cantidad),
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

    cantidad = validar_cantidad(cantidad)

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

    grupos = {}
    for r in registros:
        grupos.setdefault(r.grupo or str(r.id), []).append(r)
    return jsonify([serializar_grupo(g) for g in grupos.values()])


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

    return jsonify(serializar_grupo(obtener_grupo(registro)))


@autoconsumos.post("")
@roles_requeridos("administrador", "vendedor")
def crear():
    try:
        jornada = exigir_jornada()
        entrada = request.get_json(silent=True)
        if not isinstance(entrada, dict):
            raise ValueError("Datos invalidos")
        multiple = "detalles" in entrada
        items = entrada.get("detalles") if multiple else [entrada]
        if not isinstance(items,list) or not 1 <= len(items) <= 500 or not all(isinstance(i,dict) for i in items):
            raise ValueError("Agrega productos")
        datos = [validar_datos({**i, "responsable": entrada.get("responsable"), "motivo": entrada.get("motivo", "")}) for i in items]
        if len({i[0] for i in datos}) != len(datos):
            raise ValueError("No se permiten productos repetidos")
        registros = []
        grupo = str(uuid4())
        for producto_id, cantidad, responsable, motivo in sorted(datos):
            producto = obtener_producto_bloqueado(producto_id)
            if not producto.activo or not producto.categoria.activa:
                raise ErrorInventario("Producto no disponible")
            registro = Autoconsumo(grupo=grupo,jornada_id=jornada.id, producto_id=producto.id, usuario_id=current_user.id, cantidad=cantidad, costo_unitario=producto.precio_compra, responsable=responsable, motivo=motivo)
            db.session.add(registro)
            db.session.flush()
            registrar_movimiento(producto=producto, usuario_id=current_user.id, tipo="autoconsumo", cantidad=cantidad, referencia_id=registro.id, observaciones=f"Autoconsumo: {responsable}")
            registros.append(registro)
        db.session.commit()
    except (ValueError, ErrorInventario) as error:
        db.session.rollback()
        return jsonify(error=str(error)),400
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al registrar autoconsumo")
        return jsonify(error="No se pudo registrar el autoconsumo"),500
    return jsonify([serializar(r) for r in registros] if multiple else serializar(registros[0])),201



def obtener_grupo(r):
    if not r.grupo:
        return [r]
    return db.session.scalars(select(Autoconsumo).where(Autoconsumo.grupo == r.grupo).order_by(Autoconsumo.id)).all()


def serializar_grupo(registros):
    r = registros[0]
    d = serializar(r)
    d['detalles'] = [serializar(x) for x in registros]
    d['producto'] = ', '.join(x.producto.nombre for x in registros)
    d['cantidad'] = float(sum(x.cantidad for x in registros))
    if current_user.rol == 'administrador':
        d['costo_total'] = str(sum(x.costo_total for x in registros))
    return d


@autoconsumos.patch('/<int:registro_id>/anular')
@roles_requeridos('administrador')
def anular(registro_id):
    try:
        j = exigir_jornada()
        d = request.get_json(silent=True) or {}
        motivo = d.get('motivo')
        if not isinstance(motivo, str) or not 1 <= len(motivo.strip()) <= 250:
            raise ValueError('Ingresa el motivo de anulación')
        r = db.session.get(Autoconsumo, registro_id)
        if not r or r.jornada_id != j.id:
            raise ErrorInventario('Solo se puede anular durante la jornada original abierta')
        grupo = obtener_grupo(r)
        for x in sorted(grupo, key=lambda x:x.producto_id):
            if x.anulado or x.jornada_id != j.id:
                raise ErrorInventario('Registro no disponible para anular')
            prod = obtener_producto_bloqueado(x.producto_id)
            registrar_movimiento(prod, current_user.id, 'anulacion_autoconsumo', x.cantidad, x.id, motivo.strip())
            x.anulado = True
            x.motivo_anulacion = motivo.strip()
            x.anulado_por = current_user.id
            x.anulado_en = datetime.now(timezone.utc)
        db.session.commit()
        return jsonify(mensaje='Autoconsumo anulado')
    except (ValueError, ErrorInventario) as e:
        db.session.rollback()
        return jsonify(error=str(e)), 409
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Error al anular autoconsumo')
        return jsonify(error='No se pudo anular'),500
