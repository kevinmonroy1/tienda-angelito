from services.cantidades import cantidad as validar_cantidad
from sqlalchemy import select
from extensions import db
from models import Producto, MovimientoInventario


class ErrorInventario(Exception):
    pass


def obtener_producto_bloqueado(producto_id):
    # Bloqueamos el registro mientras se actualizan sus existencias
    consulta = (
        select(Producto)
        .where(Producto.id == producto_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    producto = db.session.scalar(consulta)

    if not producto:
        raise ErrorInventario("Producto no encontrado")

    return producto


def registrar_movimiento(
    producto,
    usuario_id,
    tipo,
    cantidad,
    referencia_id=None,
    observaciones=None
):
    try:
        cantidad = validar_cantidad(cantidad)
    except ValueError as e:
        raise ErrorInventario(str(e))

    entradas = (
        "compra",
        "ajuste_entrada",
        "anulacion_venta", "anulacion_autoconsumo"
    )

    salidas = (
        "venta",
        "autoconsumo",
        "ajuste_salida",
        "anulacion_compra"
    )

    stock_anterior = producto.stock

    if tipo in entradas:
        stock_nuevo = stock_anterior + cantidad

    elif tipo in salidas:
        stock_nuevo = stock_anterior - cantidad

    else:
        raise ErrorInventario("Tipo de movimiento invalido")

    # Evitamos que las existencias queden en negativo
    if stock_nuevo < 0:
        raise ErrorInventario(
            f"Stock insuficiente para {producto.nombre}"
        )

    if stock_nuevo > 2147483647:
        raise ErrorInventario("Limite de existencias excedido")

    producto.stock = stock_nuevo

    movimiento = MovimientoInventario(
        producto_id=producto.id,
        usuario_id=usuario_id,
        tipo=tipo,
        cantidad=cantidad,
        stock_anterior=stock_anterior,
        stock_nuevo=stock_nuevo,
        referencia_id=referencia_id,
        observaciones=observaciones
    )

    db.session.add(movimiento)

    return movimiento
