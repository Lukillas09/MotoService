from datetime import date

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio

TEXTO_OTRO = "Reemplazo de manubrio deportivo"
TEXTO_OTRO_2 = "Soldadura del caballete lateral"


class OtroTrabajoEnListadosTests(TestCase):
    """El texto de "Otro" se ve en todas las pantallas, tenga o no tipos marcados."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.cliente = Cliente.objects.create(nombre="Ana", apellido="Ficticia")
        cls.moto = Moto.objects.create(
            cliente=cls.cliente, patente="AF123XY", marca="Honda", modelo="Tornado"
        )
        cls.aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        cls.cadena = TipoMantenimiento.objects.get(nombre="Cadena / transmisión")

    def setUp(self):
        self.client.force_login(self.usuario)

    def crear_servicio(self, texto="", tipos=()):
        servicio = Servicio.objects.create(
            moto=self.moto, fecha=date(2026, 9, 1), trabajos_adicionales=texto
        )
        for tipo in tipos:
            MantenimientoRealizado.objects.create(
                servicio=servicio, tipo_mantenimiento=tipo
            )
        return servicio

    def pantallas(self):
        """Nombre -> (url, parámetros, texto de respaldo sin tipos ni texto)."""
        return {
            "listado de servicios": (
                reverse("servicios:list"),
                {},
                "Sin trabajos detallados",
            ),
            "ficha de moto": (
                reverse("motos:detail", args=[self.moto.pk]),
                {},
                "Sin trabajos detallados",
            ),
            "dashboard": (reverse("core:dashboard"), {}, "Sin detalle"),
            "busqueda global": (
                reverse("core:search"),
                {"q": "Honda"},
                "Sin trabajos detallados",
            ),
        }

    def obtener(self, url, parametros):
        response = self.client.get(url, parametros)
        self.assertEqual(response.status_code, 200)
        return response

    def test_tipo_y_texto_muestran_ambos(self):
        self.crear_servicio(TEXTO_OTRO, tipos=(self.aceite,))

        for nombre, (url, parametros, _) in self.pantallas().items():
            with self.subTest(pantalla=nombre):
                response = self.obtener(url, parametros)
                self.assertContains(response, "Cambio de aceite")
                # El dashboard es un resumen de una línea: marca "Otro" sin el texto.
                if nombre == "dashboard":
                    self.assertContains(response, "Cambio de aceite + Otro")
                    self.assertNotContains(response, TEXTO_OTRO)
                else:
                    self.assertContains(response, f"Otro: {TEXTO_OTRO}")

    def test_dashboard_resume_el_texto_como_otro_cuando_hay_tipos(self):
        self.crear_servicio(TEXTO_OTRO, tipos=(self.aceite, self.cadena))

        response = self.obtener(reverse("core:dashboard"), {})

        # Ordenados por nombre: "Cadena / transmisión" va primero.
        self.assertContains(response, "Cadena / transmisión +1 más + Otro")
        self.assertNotContains(response, TEXTO_OTRO)

    def test_sin_tipos_con_texto_muestra_otro(self):
        self.crear_servicio(TEXTO_OTRO)

        for nombre, (url, parametros, respaldo) in self.pantallas().items():
            with self.subTest(pantalla=nombre):
                response = self.obtener(url, parametros)
                self.assertContains(response, f"Otro: {TEXTO_OTRO}", count=1)
                self.assertNotContains(response, respaldo)
                # En la ficha de moto el texto ya está en el título: sin segunda línea.
                self.assertNotContains(response, "Sin otros trabajos")

    def test_ficha_de_moto_muestra_el_texto_una_sola_vez(self):
        self.crear_servicio(TEXTO_OTRO)
        self.crear_servicio(TEXTO_OTRO_2, tipos=(self.aceite,))

        response = self.obtener(reverse("motos:detail", args=[self.moto.pk]), {})

        self.assertContains(response, TEXTO_OTRO, count=1)
        self.assertContains(response, TEXTO_OTRO_2, count=1)

    def test_ficha_de_moto_con_tipos_sin_texto_dice_sin_otros_trabajos(self):
        self.crear_servicio(tipos=(self.aceite,))

        response = self.obtener(reverse("motos:detail", args=[self.moto.pk]), {})

        self.assertContains(response, "Sin otros trabajos")

    def test_sin_tipos_ni_texto_mantiene_el_respaldo(self):
        self.crear_servicio()

        for nombre, (url, parametros, respaldo) in self.pantallas().items():
            with self.subTest(pantalla=nombre):
                response = self.obtener(url, parametros)
                self.assertContains(response, respaldo)
                self.assertNotContains(response, "Otro:")

    def test_con_tipos_y_sin_texto_no_muestra_otro(self):
        self.crear_servicio(tipos=(self.aceite,))

        for nombre, (url, parametros, respaldo) in self.pantallas().items():
            with self.subTest(pantalla=nombre):
                response = self.obtener(url, parametros)
                self.assertContains(response, "Cambio de aceite")
                self.assertNotContains(response, "Otro:")
                self.assertNotContains(response, "+ Otro")
                self.assertNotContains(response, respaldo)

    def test_texto_largo_se_trunca_y_se_escapa(self):
        largo = "Reparación integral del tren delantero " * 6
        peligroso = "<b>Negrita</b> insertada"

        for nombre, (url, parametros, _) in self.pantallas().items():
            with self.subTest(pantalla=nombre, caso="largo"):
                Servicio.objects.all().delete()
                self.crear_servicio(largo)
                response = self.obtener(url, parametros)
                self.assertNotContains(response, largo.strip())
                self.assertContains(response, "Otro: Reparación integral")
                self.assertContains(response, "…")
            with self.subTest(pantalla=nombre, caso="escapado"):
                Servicio.objects.all().delete()
                self.crear_servicio(peligroso)
                response = self.obtener(url, parametros)
                self.assertContains(response, "Otro: &lt;b&gt;Negrita&lt;/b&gt;")
                self.assertNotContains(response, "<b>Negrita")

    def test_mostrar_el_texto_no_agrega_consultas_por_servicio(self):
        for nombre, (url, parametros, _) in self.pantallas().items():
            with self.subTest(pantalla=nombre):
                Servicio.objects.all().delete()
                self.crear_servicio(TEXTO_OTRO, tipos=(self.aceite,))
                with CaptureQueriesContext(connection) as con_uno:
                    self.obtener(url, parametros)

                for _ in range(4):
                    self.crear_servicio(TEXTO_OTRO_2, tipos=(self.aceite, self.cadena))
                with CaptureQueriesContext(connection) as con_cinco:
                    response = self.obtener(url, parametros)

                self.assertContains(response, "Otro")
                self.assertEqual(len(con_uno), len(con_cinco))
