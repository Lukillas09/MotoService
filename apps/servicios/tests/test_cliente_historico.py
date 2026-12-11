from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio


class ClienteHistoricoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.ana = Cliente.objects.create(nombre="Ana", apellido="Ficticia")
        cls.beto = Cliente.objects.create(nombre="Beto", apellido="Demo")
        cls.moto = Moto.objects.create(
            cliente=cls.ana, patente="AF123XY", marca="Honda", modelo="Tornado"
        )
        cls.servicio = Servicio.objects.create(moto=cls.moto, fecha=date(2026, 9, 1))
        MantenimientoRealizado.objects.create(
            servicio=cls.servicio,
            tipo_mantenimiento=TipoMantenimiento.objects.get(nombre="Cambio de aceite"),
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def transferir_la_moto_a_beto(self):
        self.moto.cliente = self.beto
        self.moto.save()

    def test_la_ficha_de_servicio_rotula_al_cliente_como_el_del_registro(self):
        response = self.client.get(reverse("servicios:detail", args=[self.servicio.pk]))

        self.assertContains(response, "<span>Cliente al registrar</span>", html=True)

    def test_dashboard_y_busqueda_marcan_al_cliente_historico_solo_tras_una_transferencia(self):
        paginas = (
            ("dashboard", reverse("core:dashboard"), {}),
            ("busqueda", reverse("core:search"), {"q": "AF123XY"}),
        )
        for nombre, url, parametros in paginas:
            with self.subTest(pagina=nombre, momento="antes"):
                response = self.client.get(url, parametros)
                self.assertContains(response, "Ana Ficticia")
                self.assertNotContains(response, "cliente histórico")

        self.transferir_la_moto_a_beto()

        for nombre, url, parametros in paginas:
            with self.subTest(pagina=nombre, momento="despues"):
                response = self.client.get(url, parametros)
                self.assertContains(response, "Ana Ficticia")
                self.assertContains(response, "cliente histórico")
