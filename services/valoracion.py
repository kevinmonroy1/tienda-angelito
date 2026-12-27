from services.cantidades import moneda


def costo_promedio(stock, costo_actual, cantidad, costo_nuevo):
    return moneda((stock * costo_actual + cantidad * costo_nuevo) / (stock + cantidad))


def metodo_pago(datos):
    metodo = datos.get('metodo_pago', 'efectivo')
    if metodo not in ('efectivo', 'transferencia', 'tarjeta'):
        raise ValueError('Método de pago inválido')
    return metodo
