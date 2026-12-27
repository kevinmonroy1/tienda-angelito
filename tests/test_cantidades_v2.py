from decimal import Decimal
import unittest
from services.cantidades import cantidad, moneda


class CantidadesTest(unittest.TestCase):
    def test_fracciones(self):
        self.assertEqual(cantidad('0.1255'), Decimal('0.1255'))
        self.assertEqual(cantidad('0', cero=True), Decimal('0'))

    def test_rechazo(self):
        for valor in ('NaN','Infinity','-1','0','0.00001',True,'2147483648'):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                cantidad(valor)

    def test_redondeo(self):
        self.assertEqual(moneda(Decimal('2.505')), Decimal('2.51'))
        self.assertEqual(moneda(Decimal('0.125')*Decimal('8')), Decimal('1.00'))


if __name__ == '__main__':
    unittest.main()
