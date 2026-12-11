from datetime import datetime

from django.test import SimpleTestCase

from apps.exportaciones.utils import (
    nombre_csv,
    nombre_excel,
    texto_seguro_planilla,
)


class ExportacionUtilsTests(SimpleTestCase):
    def test_texto_peligroso_se_exporta_como_literal(self):
        for valor in ("=2+2", "+cmd", "-10", "@SUM(A1:A2)", "\t=2+2", "+1+1", "+1-1"):
            with self.subTest(valor=valor):
                self.assertEqual(texto_seguro_planilla(valor), f"'{valor}")

    def test_texto_normal_no_se_modifica(self):
        self.assertEqual(texto_seguro_planilla("Lucía González"), "Lucía González")
        self.assertEqual(texto_seguro_planilla("Honda Tornado"), "Honda Tornado")

    def test_telefono_internacional_se_exporta_sin_apostrofo(self):
        for telefono in ("+54 9 11 5555-1234", "+54 (260) 412-3456", "+5492604123456"):
            with self.subTest(telefono=telefono):
                self.assertEqual(texto_seguro_planilla(telefono), telefono)

    def test_nombres_de_archivo_no_incluyen_datos_del_usuario(self):
        momento = datetime(2026, 9, 24, 16, 30)

        self.assertEqual(nombre_csv("clientes", momento=momento), "clientes_2026-09-24.csv")
        self.assertEqual(
            nombre_excel(momento=momento),
            "motoservice_exportacion_2026-09-24_163000.xlsx",
        )
