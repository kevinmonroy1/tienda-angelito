from services.cantidades import cantidad as validar_cantidad, moneda
from decimal import Decimal, InvalidOperation
from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Compra, DetalleCompra, Proveedor
from permissions import roles_requeridos
from services.jornada import exigir_jornada
from services.valoracion import costo_promedio, metodo_pago
from models import MovimientoInventario
from services.inventario import (
    obtener_producto_bloqueado,
    registrar_movimiento,
    ErrorInventario
)

compras = Blueprint(
    "compras",
    __name__,
    url_prefix="/api/compras"
)

MONTO_MAXIMO = Decimal("9999999999.99")


def serializar(compra):
    return {
        "id": compra.id,
        "numero_factura": compra.numero_factura,
        "metodo_pago": compra.metodo_pago,
        "proveedor_id": compra.proveedor_id,
        "proveedor": compra.proveedor.nombre,
        "usuario": compra.usuario.nombre,
        "fecha": compra.fecha.isoformat(),
        "total": str(compra.total),
        "estado": compra.estado,
        "observaciones": compra.observaciones,
        "detalles": [
            {
                "producto_id": detalle.producto_id,
                "producto": detalle.producto.nombre,
                "cantidad": float(detalle.cantidad),
                "costo_unitario": str(detalle.costo_unitario),
                "subtotal": str(detalle.subtotal)
            }
            for detalle in compra.detalles
        ]
    }


def validar_compra(datos):
    if not isinstance(datos, dict):
        raise ValueError("Datos invalidos")

    proveedor_id = datos.get("proveedor_id")
    factura = datos.get("numero_factura", "")
    observaciones = datos.get("observaciones", "")
    detalles = datos.get("detalles")

    if type(proveedor_id) is not int or not 0 < proveedor_id <= 2147483647:
        raise ValueError("Proveedor invalido")

    if not isinstance(factura, str) or len(factura) > 50:
        raise ValueError("Numero de factura invalido")

    if not isinstance(observaciones, str) or len(observaciones) > 1000:
        raise ValueError("Observaciones invalidas")

    if not isinstance(detalles, list) or not 1 <= len(detalles) <= 500:
        raise ValueError("Debe agregar productos a la compra")

    productos = []
    registrados = set()
    total = Decimal("0.00")

    for detalle in detalles:
        if not isinstance(detalle, dict):
            raise ValueError("Detalle invalido")

        producto_id = detalle.get("producto_id")
        cantidad = detalle.get("cantidad")

        if type(producto_id) is not int or not 0 < producto_id <= 2147483647:
            raise ValueError("Producto invalido")

        cantidad = validar_cantidad(cantidad)

        if producto_id in registrados:
            raise ValueError("No se permiten productos repetidos")

        try:
            costo = Decimal(str(detalle.get("costo_unitario")))

            if not costo.is_finite():
                raise ValueError("Costo invalido")

            if not 0 <= costo <= MONTO_MAXIMO:
                raise ValueError("Costo fuera de rango")

            if costo != costo.quantize(Decimal("0.01")):
                raise ValueError("Costo con demasiados decimales")

        except (InvalidOperation, TypeError):
            raise ValueError("Costo invalido")

        total += moneda(cantidad * costo)

        if total > MONTO_MAXIMO:
            raise ValueError("El total excede el limite permitido")

        registrados.add(producto_id)
        precio = detalle.get("precio_venta")
        if precio is not None and precio != "":
            try:
                precio = Decimal(str(precio))
                if not precio.is_finite() or not 0 <= precio <= MONTO_MAXIMO or precio != precio.quantize(Decimal("0.01")) or detalle.get("confirmar_precio") is not True:
                    raise ValueError("Confirma el nuevo precio de venta")
            except (InvalidOperation, TypeError):
                raise ValueError("Precio de venta invalido")
        else:
            precio = None
        productos.append((producto_id, cantidad, costo, precio))

    return proveedor_id, factura.strip(), observaciones.strip(), productos, total


@compras.get("")
@roles_requeridos("administrador")
def listar():
    consulta = select(Compra).order_by(
        Compra.fecha.desc(),
        Compra.id.desc()
    )

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(c) for c in registros])


@compras.get("/<int:compra_id>")
@roles_requeridos("administrador")
def obtener(compra_id):
    compra = db.session.get(Compra, compra_id)

    if not compra:
        return jsonify({"error": "Compra no encontrada"}), 404

    return jsonify(serializar(compra))


@compras.post("")
@roles_requeridos("administrador")
def crear():
    try:
        jornada = exigir_jornada()
        datos = validar_compra(request.get_json(silent=True))
        proveedor_id, factura, observaciones, detalles, total = datos

        proveedor = db.session.get(Proveedor, proveedor_id)

        if not proveedor or not proveedor.activo:
            return jsonify({"error": "Proveedor no disponible"}), 400

        compra = Compra(
            jornada_id=jornada.id,
            metodo_pago=metodo_pago(request.get_json()),
            proveedor_id=proveedor_id,
            usuario_id=current_user.id,
            numero_factura=factura,
            observaciones=observaciones,
            total=total,
            estado="registrada"
        )

        db.session.add(compra)
        db.session.flush()

        # Bloqueamos los productos en el mismo orden para evitar conflictos
        for producto_id, cantidad, costo, precio in sorted(detalles):
            producto = obtener_producto_bloqueado(producto_id)

            if not producto.activo or not producto.categoria.activa:
                raise ErrorInventario("Producto no disponible")

            detalle = DetalleCompra(
                compra_id=compra.id,
                producto_id=producto.id,
                cantidad=cantidad,
                costo_unitario=costo,
                costo_anterior=producto.precio_compra,
                precio_anterior=producto.precio_venta
            )

            nuevo_costo = costo_promedio(producto.stock, producto.precio_compra, cantidad, costo)
            db.session.add(detalle)

            registrar_movimiento(
                producto=producto,
                usuario_id=current_user.id,
                tipo="compra",
                cantidad=cantidad,
                referencia_id=compra.id,
                observaciones="Ingreso por compra"
            )

            # Valoramos el inventario por costo promedio ponderado.
            producto.precio_compra = nuevo_costo
            if precio is not None:
                producto.precio_venta = precio

        # Guardamos la compra y el inventario en una sola transaccion
        db.session.commit()

    except (ValueError, ErrorInventario) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al registrar compra")
        return jsonify({"error": "No se pudo registrar la compra"}), 500

    return jsonify(serializar(compra)), 201


@compras.patch("/<int:compra_id>/anular")
@roles_requeridos("administrador")
def anular(compra_id):
    try:
        jornada = exigir_jornada()
        # Bloqueamos la compra para evitar que se anule dos veces
        consulta = (
            select(Compra)
            .where(Compra.id == compra_id)
            .with_for_update()
        )

        compra = db.session.scalar(consulta)

        if not compra:
            db.session.rollback()
            return jsonify({"error": "Compra no encontrada"}), 404

        if compra.jornada_id != jornada.id:
            db.session.rollback()
            return jsonify(error="Solo se puede anular en la jornada abierta"), 409

        if compra.estado == "anulada":
            db.session.rollback()
            return jsonify({"error": "La compra ya fue anulada"}), 409

        detalles = sorted(
            compra.detalles,
            key=lambda detalle: detalle.producto_id
        )

        for detalle in detalles:
            producto = obtener_producto_bloqueado(
                detalle.producto_id
            )

            # Solo revertimos compras nuevas sin movimientos posteriores.
            ultimo = db.session.scalar(select(MovimientoInventario).where(MovimientoInventario.producto_id == producto.id).order_by(MovimientoInventario.id.desc()).limit(1))
            if detalle.costo_anterior is None or not ultimo or ultimo.tipo != 'compra' or ultimo.referencia_id != compra.id:
                raise ErrorInventario('No se puede revertir esta compra sin alterar la valoración histórica. Requiere revisión administrativa.')
            producto.precio_compra = detalle.costo_anterior
            # Conservamos el precio de venta vigente para no deshacer ediciones posteriores.
            # Retiramos las unidades que ingresaron con la compra
            registrar_movimiento(
                producto=producto,
                usuario_id=current_user.id,
                tipo="anulacion_compra",
                cantidad=detalle.cantidad,
                referencia_id=compra.id,
                observaciones="Anulacion de compra"
            )

        compra.estado = "anulada"

        db.session.commit()

    except ErrorInventario as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 409

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al anular compra")
        return jsonify({"error": "No se pudo anular la compra"}), 500

    return jsonify({
        "mensaje": "Compra anulada correctamente",
        "compra": serializar(compra)
    })
