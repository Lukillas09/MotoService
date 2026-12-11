from datetime import date

from django.test import SimpleTestCase

from apps.mantenimientos.services import EstadoMantenimiento, ResultadoMantenimiento


def resultado(**campos):
    valores = {
        "moto": None,
        "tipo_mantenimiento": None,
        "ultimo_mantenimiento": None,
        "estado": EstadoMantenimiento.AL_DIA,
    }
    valores.update(campos)
    return ResultadoMantenimiento(**valores)


class AvanceDelIntervaloTests(SimpleTestCase):
    def test_sin_intervalos_calculables_no_hay_avance(self):
        sin_datos = resultado(estado=EstadoMantenimiento.SIN_REGISTRO)

        self.assertIsNone(sin_datos.avance_km)
        self.assertIsNone(sin_datos.avance_fecha)
        self.assertIsNone(sin_datos.avance_porcentaje)

    def test_avance_por_kilometros(self):
        # Último service a los 20.000 km, próximo a los 26.000; la moto va por 24.500.
        km = resultado(ultimo_km=20000, proximo_km=26000, km_restantes=1500)

        self.assertAlmostEqual(km.avance_km, 0.75)
        self.assertEqual(km.avance_porcentaje, 75)

    def test_avance_por_fecha(self):
        fecha = resultado(
            ultima_fecha=date(2026, 1, 1),
            proxima_fecha=date(2026, 1, 11),
            dias_restantes=4,
        )

        self.assertAlmostEqual(fecha.avance_fecha, 0.6)
        self.assertEqual(fecha.avance_porcentaje, 60)

    def test_cuenta_el_limite_que_llega_primero(self):
        ambos = resultado(
            ultimo_km=20000,
            proximo_km=26000,
            km_restantes=4500,
            ultima_fecha=date(2026, 1, 1),
            proxima_fecha=date(2026, 1, 11),
            dias_restantes=1,
        )

        self.assertEqual(ambos.avance_porcentaje, 90)

    def test_vencido_queda_en_cien_y_nunca_negativo(self):
        vencido = resultado(ultimo_km=20000, proximo_km=26000, km_restantes=-800)
        recien = resultado(ultimo_km=20000, proximo_km=26000, km_restantes=6400)

        self.assertEqual(vencido.avance_porcentaje, 100)
        self.assertEqual(recien.avance_porcentaje, 0)
