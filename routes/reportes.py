from datetime import datetime, date, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from flask import Blueprint, jsonify, request
from sqlalchemy import select, func
from extensions import db
from models import (
    Producto, Venta, DetalleVenta,
    Compra, Autoconsumo
)
from permissions import roles_requeridos

reportes = Blueprint(
    "reportes",
    __name__,
    url_prefix="/api/reportes"
)

ZONA_HORARIA = ZoneInfo("America/Guatemala")


def monto(valor):
    return str(Decimal(valor or 0).quantize(Decimal("0.01")))


def obtener_periodo():
    hoy = datetime.now(ZONA_HORARIA).date()

    desde = date.fromisoformat(
        request.args.get("desde", hoy.replace(day=1).isoformat())
    )

    hasta = date.fromisoformat(
        request.args.get("hasta", hoy.isoformat())
    )

    if desde > hasta:
        raise ValueError("Rango de fechas invalido")

    if (hasta - desde).days > 365:
        raise ValueError("El periodo no puede superar 366 dias")

    inicio = datetime.combine(
        desde, time.min, tzinfo=ZONA_HORARIA
    )

    fin = datetime.combine(
        hasta + timedelta(days=1),
        time.min,
        tzinfo=ZONA_HORARIA
    )

    return desde, hasta, inicio, fin


def resumen_ventas(inicio, fin):
    consulta = select(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), 0)
    ).where(
        Venta.estado == "registrada",
        Venta.fecha >= inicio,
        Venta.fecha < fin
    )

    cantidad, total = db.session.execute(consulta).one()

    consulta_costos = (
        select(
            func.coalesce(
                func.sum(
                    func.round(DetalleVenta.cantidad * DetalleVenta.costo_unitario, 2)
                ), 0
            )
        )
        .join(Venta, Venta.id == DetalleVenta.venta_id)
        .where(
            Venta.estado == "registrada",
            Venta.fecha >= inicio,
            Venta.fecha < fin
        )
    )

    costo = db.session.scalar(consulta_costos)

    return {
        "cantidad": cantidad,
        "total": monto(total),
        "costo": monto(costo),
        "ganancia_bruta": monto(total - costo),
        "ticket_promedio": monto(
            total / cantidad if cantidad else 0
        )
    }


@reportes.get("/resumen")
@roles_requeridos("administrador")
def resumen():
    try:
        desde, hasta, inicio, fin = obtener_periodo()

    except (ValueError, OverflowError) as error:
        return jsonify({"error": str(error)}), 400

    ventas = resumen_ventas(inicio, fin)

    # Excluimos las compras anuladas
    consulta_compras = select(
        func.count(Compra.id),
        func.coalesce(func.sum(Compra.total), 0)
    ).where(
        Compra.estado == "registrada",
        Compra.fecha >= inicio,
        Compra.fecha < fin
    )

    cantidad_compras, total_compras = db.session.execute(
        consulta_compras
    ).one()

    consulta_autoconsumo = select(
        func.count(Autoconsumo.id),
        func.coalesce(func.sum(Autoconsumo.cantidad), 0),
        func.coalesce(
            func.sum(
                func.round(Autoconsumo.cantidad * Autoconsumo.costo_unitario, 2)
            ), 0
        )
    ).where(
        Autoconsumo.fecha >= inicio,
        Autoconsumo.fecha < fin,
        Autoconsumo.anulado.is_(False)
    )

    registros, unidades, costo_autoconsumo = (
        db.session.execute(consulta_autoconsumo).one()
    )

    # Calculamos el valor actual de las existencias
    consulta_inventario = select(
        func.count(Producto.id),
        func.coalesce(func.sum(Producto.stock), 0),
        func.coalesce(
            func.sum(Producto.stock * Producto.precio_compra), 0
        ),
        func.coalesce(
            func.sum(Producto.stock * Producto.precio_venta), 0
        )
    )

    productos, existencias, valor_costo, valor_venta = (
        db.session.execute(consulta_inventario).one()
    )

    activos = db.session.scalar(
        select(func.count(Producto.id)).where(
            Producto.activo.is_(True)
        )
    )

    stock_bajo = db.session.scalar(
        select(func.count(Producto.id)).where(
            Producto.activo.is_(True),
            Producto.stock <= Producto.stock_minimo
        )
    )

    agotados = db.session.scalar(
        select(func.count(Producto.id)).where(
            Producto.activo.is_(True),
            Producto.stock == 0
        )
    )

    return jsonify({
        "periodo": {
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat()
        },
        "moneda": "GTQ",
        "ventas": ventas,
        "compras": {
            "cantidad": cantidad_compras,
            "total": monto(total_compras)
        },
        "autoconsumo": {
            "registros": registros,
            "unidades": float(unidades),
            "costo_total": monto(costo_autoconsumo)
        },
        "inventario": {
            "productos_totales": productos,
            "productos_activos": activos,
            "existencias": float(existencias),
            "stock_bajo": stock_bajo,
            "agotados": agotados,
            "valor_costo": monto(valor_costo),
            "valor_venta_estimado": monto(valor_venta)
        }
    })


@reportes.get("/ventas-diarias")
@roles_requeridos("administrador")
def ventas_diarias():
    try:
        desde, hasta, inicio, fin = obtener_periodo()

    except (ValueError, OverflowError) as error:
        return jsonify({"error": str(error)}), 400

    fecha_local = func.date(
        func.timezone("America/Guatemala", Venta.fecha)
    )

    consulta = (
        select(
            fecha_local,
            func.count(Venta.id),
            func.coalesce(func.sum(Venta.total), 0)
        )
        .where(
            Venta.estado == "registrada",
            Venta.fecha >= inicio,
            Venta.fecha < fin
        )
        .group_by(fecha_local)
        .order_by(fecha_local)
    )

    registros = {
        fecha: {
            "cantidad": cantidad,
            "total": monto(total)
        }
        for fecha, cantidad, total
        in db.session.execute(consulta).all()
    }

    resultados = []
    dia = desde

    # Incluimos los dias sin ventas para completar la grafica
    while dia <= hasta:
        datos = registros.get(
            dia,
            {"cantidad": 0, "total": "0.00"}
        )

        resultados.append({
            "fecha": dia.isoformat(),
            **datos
        })

        dia += timedelta(days=1)

    return jsonify(resultados)


@reportes.get("/productos-mas-vendidos")
@roles_requeridos("administrador")
def productos_mas_vendidos():
    try:
        desde, hasta, inicio, fin = obtener_periodo()
        limite = int(request.args.get("limite", 10))

        if not 1 <= limite <= 100:
            raise ValueError("Limite invalido")

    except (ValueError, OverflowError) as error:
        return jsonify({"error": str(error)}), 400

    unidades = func.sum(DetalleVenta.cantidad)

    ingresos = func.sum(
        func.round(DetalleVenta.cantidad * DetalleVenta.precio_unitario, 2)
    )

    consulta = (
        select(
            Producto.id,
            Producto.codigo,
            Producto.nombre,
            unidades,
            ingresos
        )
        .select_from(DetalleVenta)
        .join(Producto, Producto.id == DetalleVenta.producto_id)
        .join(Venta, Venta.id == DetalleVenta.venta_id)
        .where(
            Venta.estado == "registrada",
            Venta.fecha >= inicio,
            Venta.fecha < fin
        )
        .group_by(
            Producto.id,
            Producto.codigo,
            Producto.nombre
        )
        .order_by(unidades.desc(), Producto.id.asc())
        .limit(limite)
    )

    return jsonify([
        {
            "producto_id": producto_id,
            "codigo": codigo,
            "nombre": nombre,
            "unidades_vendidas": float(cantidad),
            "ingresos": monto(total)
        }
        for producto_id, codigo, nombre, cantidad, total
        in db.session.execute(consulta).all()
    ])


@reportes.get("/stock-bajo")
@roles_requeridos("administrador")
def productos_stock_bajo():
    consulta = (
        select(Producto)
        .where(
            Producto.activo.is_(True),
            Producto.stock <= Producto.stock_minimo
        )
        .order_by(Producto.stock.asc(), Producto.id.asc())
    )

    productos = db.session.scalars(consulta).all()

    return jsonify([
        {
            "id": producto.id,
            "codigo": producto.codigo,
            "nombre": producto.nombre,
            "stock": float(producto.stock),
            "stock_minimo": float(producto.stock_minimo),
            "faltante": float(max(0, producto.stock_minimo - producto.stock)),
            "agotado": producto.stock == 0
        }
        for producto in productos
    ])
