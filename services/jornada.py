from decimal import Decimal, InvalidOperation
from sqlalchemy import select, func, text
from extensions import db
from models import Jornada, Venta, DetalleVenta, Compra, Autoconsumo, Abono, Gasto, Cliente
from services.inventario import ErrorInventario


def dinero(valor, positivo=False):
    try:
        n = Decimal(str(valor))
        if not n.is_finite() or not 0 <= n <= Decimal('9999999999.99') or n != n.quantize(Decimal('.01')) or (positivo and not n):
            raise ValueError()
        return n.quantize(Decimal('.01'))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Monto invalido')


def bloquear_jornada():
    # Serializa la apertura, cierre y operaciones de caja.
    db.session.execute(text('SELECT pg_advisory_xact_lock(728411)'))
    return db.session.scalar(select(Jornada).where(Jornada.cierre.is_(None)))


def exigir_jornada():
    j = bloquear_jornada()
    if not j:
        raise ErrorInventario('Debes abrir la tienda primero')
    return j


def suma(columna, *filtros):
    return db.session.scalar(select(func.coalesce(func.sum(columna), 0)).where(*filtros))


def saldo(cliente):
    return cliente.saldo_inicial + suma(Venta.total, Venta.cliente_id == cliente.id, Venta.estado == 'registrada') - suma(Abono.monto, Abono.cliente_id == cliente.id)


def resumen(j):
    vf = (Venta.jornada_id == j.id, Venta.estado == 'registrada')
    total = suma(Venta.total, *vf)
    efectivo = suma(Venta.total, *vf, Venta.metodo_pago == 'efectivo')
    transferencia = suma(Venta.total, *vf, Venta.metodo_pago == 'transferencia')
    tarjeta = suma(Venta.total, *vf, Venta.metodo_pago == 'tarjeta')
    fiado = suma(Venta.total, *vf, Venta.metodo_pago == 'fiado')
    costo = db.session.scalar(select(func.coalesce(func.sum(func.round(DetalleVenta.cantidad * DetalleVenta.costo_unitario, 2)), 0)).join(Venta).where(*vf))
    compras = suma(Compra.total, Compra.jornada_id == j.id, Compra.estado == 'registrada')
    gastos = suma(Gasto.monto, Gasto.jornada_id == j.id, Gasto.anulado.is_(False))
    abonos = suma(Abono.monto, Abono.jornada_id == j.id)
    compras_efectivo = suma(Compra.total, Compra.jornada_id == j.id, Compra.estado == 'registrada', Compra.metodo_pago == 'efectivo')
    gastos_efectivo = suma(Gasto.monto, Gasto.jornada_id == j.id, Gasto.anulado.is_(False), Gasto.metodo_pago == 'efectivo')
    abonos_efectivo = suma(Abono.monto, Abono.jornada_id == j.id, Abono.metodo_pago == 'efectivo')
    consumo = suma(func.round(Autoconsumo.cantidad * Autoconsumo.costo_unitario, 2), Autoconsumo.jornada_id == j.id, Autoconsumo.anulado.is_(False))
    valores = dict(inicial=j.efectivo_inicial, ventas=total, efectivo=efectivo, transferencia=transferencia, tarjeta=tarjeta, fiado=fiado, costo_ventas=costo, ganancia_bruta=total-costo, compras=compras, gastos=gastos, abonos=abonos, autoconsumo=consumo, compras_efectivo=compras_efectivo, gastos_efectivo=gastos_efectivo, abonos_efectivo=abonos_efectivo, efectivo_esperado=j.efectivo_inicial+efectivo+abonos_efectivo-compras_efectivo-gastos_efectivo)
    if j.efectivo_real is not None:
        valores.update(efectivo_contado=j.efectivo_real, diferencia=j.efectivo_real-valores['efectivo_esperado'])
    return {k: str(Decimal(v).quantize(Decimal('.01'))) for k,v in valores.items()}
