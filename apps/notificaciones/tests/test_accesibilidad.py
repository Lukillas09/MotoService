import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.notificaciones.forms import PosponerForm
from apps.notificaciones.services import marcar_contactado
from apps.servicios.models import Servicio


class PanelDeSeguimientoAccesibleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        cadena = TipoMantenimiento.objects.get(nombre="Cadena / transmisión")
        for tipo in (aceite, cadena):
            tipo.genera_recordatorio = True
            tipo.intervalo_km = 3000
            tipo.aviso_km = 0
            tipo.save()
        cliente = Cliente.objects.create(nombre="Ana", telefono="260 4123456")
        cls.moto = Moto.objects.create(
            cliente=cliente, patente="AF123XY", marca="Honda", modelo="Tornado",
            kilometraje_actual=32000,
        )
        servicio = Servicio.objects.create(
            moto=cls.moto, fecha=timezone.localdate() - timedelta(days=20), kilometraje=20000
        )
        cls.base_aceite = MantenimientoRealizado.objects.create(
            servicio=servicio, tipo_mantenimiento=aceite
        )
        MantenimientoRealizado.objects.create(servicio=servicio, tipo_mantenimiento=cadena)
        # El aceite ya fue contactado: su panel muestra también "Reabrir seguimiento".
        marcar_contactado(
            moto_id=cls.moto.pk,
            tipo_id=aceite.pk,
            mantenimiento_base_esperado_id=cls.base_aceite.pk,
            usuario=cls.usuario,
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def pagina(self):
        response = self.client.get(reverse("notificaciones:alertas"), {"seguimiento": "todos"})
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_cada_textarea_del_panel_tiene_etiqueta_asociada_e_id_unico(self):
        html = self.pagina()
        textareas = re.findall(r"<textarea\b[^>]*>", html)

        # Dos alertas: contactar, posponer, turno, no interesado, nota (+ reabrir en una).
        self.assertGreaterEqual(len(textareas), 11)
        ids = []
        for etiqueta in textareas:
            with self.subTest(textarea=etiqueta):
                identificador = re.search(r'\bid="([^"]+)"', etiqueta)
                if identificador is None:
                    self.assertIn("aria-label=", etiqueta)
                    continue
                ids.append(identificador.group(1))
                self.assertIn(f'for="{identificador.group(1)}"', html)
        self.assertEqual(len(ids), len(set(ids)), "hay ids repetidos en el panel")

    def test_cada_etiqueta_for_apunta_a_un_elemento_que_existe(self):
        html = self.pagina()

        for destino in re.findall(r'<label\b[^>]*\bfor="([^"]+)"', html):
            with self.subTest(destino=destino):
                self.assertEqual(html.count(f'id="{destino}"'), 1)

    def test_las_opciones_de_plazo_salen_del_formulario(self):
        html = self.pagina()

        for valor, etiqueta in PosponerForm.base_fields["plazo"].choices:
            with self.subTest(valor=valor):
                self.assertIn(f'<option value="{valor}">{etiqueta}</option>', html)
