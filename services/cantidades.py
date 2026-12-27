from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def cantidad(valor, cero=False):
    try:
        n=Decimal(str(valor))
        if not n.is_finite() or n<0 or (not cero and not n) or n>2147483647 or n!=n.quantize(Decimal('.0001')):
            raise ValueError()
        return n
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Cantidad invalida (maximo cuatro decimales)')


def moneda(valor):
    return Decimal(valor).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
