from services.cantidades import cantidad as validar_cantidad, moneda
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import MovimientoInventario
from permissions import roles_requeridos
from services.inventario import (
    obtener_producto_bloqueado,
    registrar_movimiento,
    ErrorInventario
)

inventario = Blueprint(
    "inventario",
    __name__,
    url_prefix="/api/inventario"
)

ZONA_HORARIA = ZoneInfo("America/Guatemala")

TIPOS_MOVIMIENTO = (
    "compra",
    "venta",
    "autoconsumo",
    "ajuste_entrada",
    "ajuste_salida",
    "anulacion_venta",
    "anulacion_compra", "anulacion_autoconsumo"
)


def serializar(movimiento):
    return {
        "id": movimiento.id,
        "producto_id": movimiento.producto_id,
        "producto": movimiento.producto.nombre,
        "codigo": movimiento.producto.codigo,
        "usuario_id": movimiento.usuario_id,
        "usuario": movimiento.usuario.nombre,
        "tipo": movimiento.tipo,
        "cantidad": float(movimiento.cantidad),
        "stock_anterior": float(movimiento.stock_anterior),
        "stock_nuevo": float(movimiento.stock_nuevo),
        "referencia_id": movimiento.referencia_id,
        "observaciones": movimiento.observaciones,
        "fecha": movimiento.fecha.astimezone(
            ZONA_HORARIA
        ).isoformat()
    }


@inventario.get("/movimientos")
@roles_requeridos("administrador")
def listar_movimientos():
    consulta = select(MovimientoInventario)

    # Aplicamos los filtros seleccionados por el usuario
    for campo in ("producto_id", "usuario_id"):
        valor = request.args.get(campo)

        if valor is not None:
            try:
                valor = int(valor)

                if not 0 < valor <= 2147483647:
                    raise ValueError()

            except ValueError:
                return jsonify({"error": f"{campo} invalido"}), 400

            consulta = consulta.where(
                getattr(MovimientoInventario, campo) == valor
            )

    tipo = request.args.get("tipo")

    if tipo:
        if tipo not in TIPOS_MOVIMIENTO:
            return jsonify({"error": "Tipo de movimiento invalido"}), 400

        consulta = consulta.where(
            MovimientoInventario.tipo == tipo
        )

    desde = request.args.get("desde")
    hasta = request.args.get("hasta")

    try:
        fecha_desde = date.fromisoformat(desde) if desde else None
        fecha_hasta = date.fromisoformat(hasta) if hasta else None

        if fecha_desde and fecha_hasta and fecha_desde > fecha_hasta:
            raise ValueError()

        if fecha_desde:
            inicio = datetime.combine(
                fecha_desde,
                time.min,
                tzinfo=ZONA_HORARIA
            )

            consulta = consulta.where(
                MovimientoInventario.fecha >= inicio
            )

        if fecha_hasta:
            fin = datetime.combine(
                fecha_hasta + timedelta(days=1),
                time.min,
                tzinfo=ZONA_HORARIA
            )

            consulta = consulta.where(
                MovimientoInventario.fecha < fin
            )

    except (ValueError, OverflowError):
        return jsonify({"error": "Rango de fechas invalido"}), 400

    # Limitamos los resultados para no cargar todo el historial
    try:
        pagina = int(request.args.get("pagina", 1))
        limite = int(request.args.get("limite", 50))

        if not 1 <= pagina <= 100000 or not 1 <= limite <= 100:
            raise ValueError()

    except ValueError:
        return jsonify({"error": "Paginacion invalida"}), 400

    total = db.session.scalar(
        select(func.count()).select_from(consulta.subquery())
    )

    consulta = (
        consulta
        .order_by(
            MovimientoInventario.fecha.desc(),
            MovimientoInventario.id.desc()
        )
        .offset((pagina - 1) * limite)
        .limit(limite)
    )

    registros = db.session.scalars(consulta).all()

    return jsonify({
        "movimientos": [serializar(m) for m in registros],
        "pagina": pagina,
        "limite": limite,
        "total": total,
        "paginas": (total + limite - 1) // limite
    })


@inventario.get("/movimientos/<int:movimiento_id>")
@roles_requeridos("administrador")
def obtener_movimiento(movimiento_id):
    movimiento = db.session.get(
        MovimientoInventario,
        movimiento_id
    )

    if not movimiento:
        return jsonify({"error": "Movimiento no encontrado"}), 404

    return jsonify(serializar(movimiento))


@inventario.post("/ajustes")
@roles_requeridos("administrador")
def registrar_ajuste():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "Datos invalidos"}), 400

    producto_id = datos.get("producto_id")
    cantidad = datos.get("cantidad")
    tipo = datos.get("tipo")
    motivo = datos.get("motivo")

    if type(producto_id) is not int or not 0 < producto_id <= 2147483647:
        return jsonify({"error": "Producto invalido"}), 400

    try:
        cantidad = validar_cantidad(cantidad)
    except ValueError as e:
        return jsonify(error=str(e)),400

    if tipo not in ("ajuste_entrada", "ajuste_salida"):
        return jsonify({"error": "Tipo de ajuste invalido"}), 400

    if not isinstance(motivo, str):
        return jsonify({"error": "Motivo invalido"}), 400

    motivo = motivo.strip()

    if not motivo or len(motivo) > 250:
        return jsonify({"error": "Debe ingresar un motivo valido"}), 400

    try:
        producto = obtener_producto_bloqueado(producto_id)

        # Registramos el ajuste sin generar compras ni ventas
        movimiento = registrar_movimiento(
            producto=producto,
            usuario_id=current_user.id,
            tipo=tipo,
            cantidad=cantidad,
            observaciones=motivo
        )

        db.session.commit()

    except ErrorInventario as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al ajustar inventario")

        return jsonify({
            "error": "No se pudo registrar el ajuste"
        }), 500

    return jsonify(serializar(movimiento)), 201
