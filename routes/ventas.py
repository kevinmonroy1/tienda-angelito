from services.cantidades import cantidad as validar_cantidad, moneda
from decimal import Decimal
from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Venta, DetalleVenta, Cliente, Abono
from permissions import roles_requeridos
from services.jornada import exigir_jornada, bloquear_jornada, dinero, saldo
from uuid import UUID
from hashlib import sha256
import json
from services.inventario import (
    obtener_producto_bloqueado,
    registrar_movimiento,
    ErrorInventario
)

ventas = Blueprint(
    "ventas",
    __name__,
    url_prefix="/api/ventas"
)

MONTO_MAXIMO = Decimal("9999999999.99")


def serializar(venta):
    administrador = current_user.rol == "administrador"

    datos = {
        "id": venta.id,
        "cliente_id": venta.cliente_id,
        "jornada_id": venta.jornada_id,
        "usuario": venta.usuario.nombre,
        "fecha": venta.fecha.isoformat(),
        "total": str(venta.total),
        "metodo_pago": venta.metodo_pago,
        "estado": venta.estado,
        "detalles": []
    }

    ganancia = Decimal("0.00")

    for detalle in venta.detalles:
        registro = {
            "producto_id": detalle.producto_id,
            "producto": detalle.producto.nombre,
            "cantidad": float(detalle.cantidad),
            "precio_unitario": str(detalle.precio_unitario),
            "subtotal": str(detalle.subtotal)
        }

        # Los vendedores no pueden consultar costos ni ganancias
        if administrador:
            registro["costo_unitario"] = str(detalle.costo_unitario)
            registro["ganancia"] = str(detalle.ganancia)
            ganancia += detalle.ganancia

        datos["detalles"].append(registro)

    if administrador:
        datos["ganancia_total"] = str(ganancia)

    return datos


def validar_venta(datos):
    if not isinstance(datos, dict):
        raise ValueError("Datos invalidos")

    metodo_pago = datos.get("metodo_pago", "efectivo")
    detalles = datos.get("detalles")

    if metodo_pago not in ("efectivo", "tarjeta", "transferencia", "fiado"):
        raise ValueError("Metodo de pago invalido")

    if not isinstance(detalles, list) or not 1 <= len(detalles) <= 500:
        raise ValueError("Debe agregar productos a la venta")

    productos = []
    registrados = set()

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

        registrados.add(producto_id)
        productos.append((producto_id, cantidad))

    return metodo_pago, productos


@ventas.get("")
@roles_requeridos("administrador", "vendedor")
def listar():
    consulta = select(Venta).order_by(
        Venta.fecha.desc(),
        Venta.id.desc()
    )

    # Cada vendedor puede consultar solamente sus propias ventas
    if current_user.rol == "vendedor":
        consulta = consulta.where(
            Venta.usuario_id == current_user.id
        )

    registros = db.session.scalars(consulta).all()

    return jsonify([serializar(v) for v in registros])


@ventas.get("/<int:venta_id>")
@roles_requeridos("administrador", "vendedor")
def obtener(venta_id):
    venta = db.session.get(Venta, venta_id)

    if not venta:
        return jsonify({"error": "Venta no encontrada"}), 404

    if (
        current_user.rol == "vendedor"
        and venta.usuario_id != current_user.id
    ):
        return jsonify({"error": "Venta no encontrada"}), 404

    return jsonify(serializar(venta))


@ventas.post("")
@roles_requeridos("administrador", "vendedor")
def crear():
    try:
        entrada = request.get_json(silent=True)
        metodo_pago, detalles = validar_venta(entrada)
        jornada = bloquear_jornada()
        clave = entrada.get('solicitud_id')
        huella = None
        if clave is not None:
            try:
                clave = str(UUID(clave))
            except (ValueError, TypeError, AttributeError):
                raise ValueError('Identificador de operación inválido')
            huella = sha256(json.dumps(entrada, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            existente = db.session.scalar(select(Venta).where(Venta.usuario_id == current_user.id, Venta.solicitud_id == clave))
            if existente:
                if existente.solicitud_hash != huella:
                    return jsonify(error='El identificador ya corresponde a otra venta'),409
                return jsonify(serializar(existente)),200
        if not jornada:
            raise ErrorInventario('Debes abrir la tienda primero')
        if clave is not None and entrada.get('jornada_id') != jornada.id:
            raise ValueError('La jornada original ya no está abierta')
        cliente = None
        if metodo_pago == "fiado":
            cid = entrada.get("cliente_id")
            cliente = db.session.get(Cliente, cid) if type(cid) is int and 0 < cid <= 2147483647 else None
            if not cliente:
                raise ValueError("Selecciona un cliente")

        venta = Venta(
            jornada_id=jornada.id,
            cliente_id=cliente.id if cliente else None,
            solicitud_id=clave, solicitud_hash=huella,
            usuario_id=current_user.id,
            metodo_pago=metodo_pago,
            estado="registrada",
            total=Decimal("0.00")
        )

        db.session.add(venta)
        db.session.flush()

        total = Decimal("0.00")

        for producto_id, cantidad in sorted(detalles):
            producto = obtener_producto_bloqueado(producto_id)

            if not producto.activo or not producto.categoria.activa:
                raise ErrorInventario("Producto no disponible")

            # Tomamos los precios directamente de la base de datos
            precio = producto.precio_venta
            costo = producto.precio_compra

            total += moneda(precio * cantidad)

            if total > MONTO_MAXIMO:
                raise ValueError("El total excede el limite permitido")

            detalle = DetalleVenta(
                venta_id=venta.id,
                producto_id=producto.id,
                cantidad=cantidad,
                precio_unitario=precio,
                costo_unitario=costo
            )

            db.session.add(detalle)

            registrar_movimiento(
                producto=producto,
                usuario_id=current_user.id,
                tipo="venta",
                cantidad=cantidad,
                referencia_id=venta.id,
                observaciones="Salida por venta"
            )

        if "total_confirmado" in entrada and dinero(entrada["total_confirmado"]) != total:
            raise ValueError("El precio cambio. Revisa el carrito")
        if metodo_pago == "efectivo" and "efectivo_recibido" in entrada and dinero(entrada["efectivo_recibido"]) < total:
            raise ValueError("Efectivo insuficiente")
        venta.total = total

        # Guardamos la venta y los movimientos en una sola transaccion
        db.session.commit()

    except (ValueError, ErrorInventario) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al registrar venta")
        return jsonify({"error": "No se pudo registrar la venta"}), 500

    return jsonify(serializar(venta)), 201


@ventas.patch("/<int:venta_id>/anular")
@roles_requeridos("administrador")
def anular(venta_id):
    try:
        jornada = exigir_jornada()
        # Bloqueamos la venta para evitar anulaciones duplicadas
        consulta = (
            select(Venta)
            .where(Venta.id == venta_id)
            .with_for_update()
        )

        venta = db.session.scalar(consulta)

        if not venta:
            db.session.rollback()
            return jsonify({"error": "Venta no encontrada"}), 404

        if venta.jornada_id != jornada.id:
            db.session.rollback()
            return jsonify(error="Solo se puede anular en la jornada abierta"), 409

        if venta.estado == "anulada":
            db.session.rollback()
            return jsonify({"error": "La venta ya fue anulada"}), 409

        if venta.cliente_id:
            cliente = db.session.get(Cliente, venta.cliente_id)
            if saldo(cliente) < venta.total:
                raise ErrorInventario("La anulacion dejaria un saldo de cliente negativo")

        detalles = sorted(
            venta.detalles,
            key=lambda detalle: detalle.producto_id
        )

        # Devolvemos al inventario los productos de la venta
        for detalle in detalles:
            producto = obtener_producto_bloqueado(
                detalle.producto_id
            )

            registrar_movimiento(
                producto=producto,
                usuario_id=current_user.id,
                tipo="anulacion_venta",
                cantidad=detalle.cantidad,
                referencia_id=venta.id,
                observaciones="Anulacion de venta"
            )

        venta.estado = "anulada"

        db.session.commit()

    except ErrorInventario as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 409

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al anular venta")
        return jsonify({"error": "No se pudo anular la venta"}), 500

    return jsonify({
        "mensaje": "Venta anulada correctamente",
        "venta": serializar(venta)
    })
