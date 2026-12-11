from datetime import date

from django.test import SimpleTestCase, TestCase

from apps.clientes.models import Cliente
from apps.motos.models import Moto
from apps.servicios.admin import ServicioAdminForm
from apps.servicios.forms import ServicioForm
from apps.servicios.models import Servicio
from apps.servicios.services import kilometraje_menor_sin_confirmar


class ReglaKilometrajeMenorCompartidaTests(TestCase):
    """La misma regla vale en el formulario del taller y en el admin."""

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Cliente.objects.create(nombre="Carlos")
        cls.moto = Moto.objects.create(
            cliente=cls.cliente,
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=20000,
        )

    def datos(self, **cambios):
        datos = {
            "moto": self.moto.pk,
            "fecha": date.today().isoformat(),
            "kilometraje": 19000,
            "estado": Servicio.Estado.FINALIZADO,
            "mantenimientos": [],
            "trabajos_adicionales": "",
            "observaciones": "",
            "precio_total": "",
        }
        datos.update(cambios)
        return datos

    def test_formulario_del_taller_informa_el_ultimo_kilometraje_con_miles(self):
        form = ServicioForm(data=self.datos())

        self.assertEqual(
            form.errors["confirmar_kilometraje_menor"],
            [
                "Confirmá el kilometraje menor para guardar este servicio. "
                "El último registrado es 20.000 km."
            ],
        )

    def test_admin_exige_confirmar_un_kilometraje_menor(self):
        form = ServicioAdminForm(data=self.datos())

        self.assertEqual(
            form.errors["confirmar_kilometraje_menor"],
            ["Confirmá el valor antes de guardar."],
        )

    def test_admin_acepta_el_kilometraje_menor_confirmado(self):
        form = ServicioAdminForm(data=self.datos(confirmar_kilometraje_menor="on"))

        self.assertNotIn("confirmar_kilometraje_menor", form.errors)

    def test_admin_no_exige_confirmar_si_el_kilometraje_no_cambia_al_editar(self):
        servicio = Servicio.objects.create(moto=self.moto, kilometraje=18000)
        form = ServicioAdminForm(
            data=self.datos(kilometraje=18000, fecha=servicio.fecha.isoformat()),
            instance=servicio,
        )

        self.assertNotIn("confirmar_kilometraje_menor", form.errors)

    def test_admin_exige_confirmar_si_al_editar_baja_el_kilometraje(self):
        servicio = Servicio.objects.create(moto=self.moto, kilometraje=21000)
        form = ServicioAdminForm(
            data=self.datos(kilometraje=19000, fecha=servicio.fecha.isoformat()),
            instance=servicio,
        )

        self.assertIn("confirmar_kilometraje_menor", form.errors)


class KilometrajeMenorSinConfirmarTests(SimpleTestCase):
    class _Moto:
        def __init__(self, kilometraje_actual):
            self.kilometraje_actual = kilometraje_actual

    class _Servicio:
        def __init__(self, pk=None, kilometraje=None):
            self.pk = pk
            self.kilometraje = kilometraje

    def test_tabla_de_verdad(self):
        moto = self._Moto(20000)
        nuevo = self._Servicio()
        existente = self._Servicio(pk=1, kilometraje=18000)
        casos = (
            # (servicio, moto, kilometraje, confirmado, requiere confirmar)
            (nuevo, moto, 19000, False, True),
            (nuevo, moto, 19000, True, False),
            (nuevo, moto, 20000, False, False),
            (nuevo, moto, 25000, False, False),
            (nuevo, moto, None, False, False),
            (nuevo, None, 19000, False, False),
            (nuevo, self._Moto(None), 19000, False, False),
            (existente, moto, 18000, False, False),
            (existente, moto, 17000, False, True),
            (existente, moto, 17000, True, False),
        )
        for servicio, moto_caso, kilometraje, confirmado, esperado in casos:
            with self.subTest(
                pk=servicio.pk,
                moto=getattr(moto_caso, "kilometraje_actual", None),
                kilometraje=kilometraje,
                confirmado=confirmado,
            ):
                self.assertIs(
                    kilometraje_menor_sin_confirmar(
                        servicio, moto_caso, kilometraje, confirmado
                    ),
                    esperado,
                )
