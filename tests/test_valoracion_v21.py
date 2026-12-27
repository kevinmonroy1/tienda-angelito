from decimal import Decimal as D
import unittest
from services.valoracion import costo_promedio, metodo_pago

class ValoracionTests(unittest.TestCase):
    def test_promedio(self):
        self.assertEqual(costo_promedio(D('10'),D('5'),D('10'),D('7')),D('6.00'))
    def test_sin_existencias(self):
        self.assertEqual(costo_promedio(D('0'),D('5'),D('2'),D('9')),D('9.00'))
    def test_redondeo(self):
        self.assertEqual(costo_promedio(D('1'),D('1.00'),D('1'),D('1.01')),D('1.01'))
    def test_metodos(self):
        self.assertEqual(metodo_pago({}),'efectivo')
        self.assertEqual(metodo_pago({'metodo_pago':'transferencia'}),'transferencia')
        self.assertEqual(metodo_pago({'metodo_pago':'tarjeta'}),'tarjeta')
        with self.assertRaises(ValueError):metodo_pago({'metodo_pago':'fiado'})

if __name__ == '__main__': unittest.main()
