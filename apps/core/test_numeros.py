from django.test import SimpleTestCase

from apps.core.numeros import formatear_miles
from apps.core.templatetags.formato import miles


class FormatearMilesTests(SimpleTestCase):
    def test_usa_punto_como_separador_de_miles(self):
        casos = {0: "0", 999: "999", 1000: "1.000", 12345: "12.345", 1234567: "1.234.567"}
        for valor, esperado in casos.items():
            with self.subTest(valor=valor):
                self.assertEqual(formatear_miles(valor), esperado)

    def test_acepta_texto_numerico_y_trunca_decimales(self):
        self.assertEqual(formatear_miles("12345"), "12.345")
        self.assertEqual(formatear_miles(12345.9), "12.345")

    def test_valor_no_numerico_levanta_error(self):
        with self.assertRaises(ValueError):
            formatear_miles("abc")
        with self.assertRaises(TypeError):
            formatear_miles(None)


class FiltroMilesTests(SimpleTestCase):
    def test_vacios_devuelven_cadena_vacia(self):
        self.assertEqual(miles(None), "")
        self.assertEqual(miles(""), "")

    def test_formatea_numeros(self):
        self.assertEqual(miles(12345), "12.345")
        self.assertEqual(miles("12345"), "12.345")

    def test_valor_no_numerico_se_devuelve_tal_cual(self):
        self.assertEqual(miles("abc"), "abc")
