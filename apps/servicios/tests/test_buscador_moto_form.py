import re
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio


def buscar(html, patron):
    coincidencia = re.search(patron, html, re.S)
    assert coincidencia, f"no aparece {patron!r} en la página"
    return coincidencia.group(0)


class BuscadorMotoFormularioTests(TestCase):
    """El alta elige la moto con un buscador; el valor viaja en un campo oculto."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.cliente = Cliente.objects.create(
            nombre="Carlos", apellido="González", telefono="260 4123456"
        )
        cls.moto = Moto.objects.create(
            cliente=cls.cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=10000,
        )
        cls.moto_archivada = Moto.objects.create(
            cliente=cls.cliente, marca="Yamaha", modelo="FZ", activo=False
        )
        cls.cliente_archivado = Cliente.objects.create(nombre="Ana", apellido="Pérez")
        cls.moto_cliente_archivado = Moto.objects.create(
            cliente=cls.cliente_archivado, marca="Suzuki", modelo="GN"
        )
        cls.cliente_archivado.activo = False
        cls.cliente_archivado.save(update_fields=("activo", "actualizado_en"))
        cls.aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")

    def setUp(self):
        self.client.force_login(self.usuario)

    def datos_servicio(self, **cambios):
        datos = {
            "moto": self.moto.pk,
            "fecha": date.today().isoformat(),
            "kilometraje": 12000,
            "estado": Servicio.Estado.FINALIZADO,
            "mantenimientos": [self.aceite.pk],
            "trabajos_adicionales": "",
            "observaciones": "",
            "precio_total": "",
        }
        datos.update(cambios)
        return datos

    def campo_oculto(self, html):
        return buscar(html, r'<input[^>]*name="moto"[^>]*>')

    def combobox(self, html):
        return buscar(html, r'<input id="moto-buscar"[^>]*>')

    def test_alta_sin_moto_muestra_el_buscador_accesible(self):
        response = self.client.get(reverse("servicios:create"))
        html = response.content.decode()

        self.assertContains(response, '<label class="form-label" for="moto-buscar">')
        combobox = self.combobox(html)
        for atributo in (
            'role="combobox"',
            'aria-expanded="false"',
            'aria-controls="moto-sugerencias-lista"',
            'aria-autocomplete="list"',
            'hx-trigger="input changed delay:250ms, search"',
            'hx-sync="this:replace"',
            'form="moto-busqueda-sin-js"',
            'name="q"',
        ):
            with self.subTest(atributo=atributo):
                self.assertIn(atributo, combobox)
        self.assertNotIn("aria-invalid", combobox)
        self.assertRegex(
            html, r'<div id="moto-buscador-estado"[^>]*aria-live="polite"'
        )
        self.assertContains(
            response,
            f'<form id="moto-busqueda-sin-js" method="get" action="{reverse("servicios:buscar_motos")}"></form>',
        )

    def test_alta_sin_moto_tiene_un_solo_campo_moto_oculto_y_ningun_select_de_moto(self):
        response = self.client.get(reverse("servicios:create"))
        html = response.content.decode()

        self.assertEqual(html.count('name="moto"'), 1)
        campo = self.campo_oculto(html)
        self.assertIn('type="hidden"', campo)
        self.assertIn('id="id_moto"', campo)
        self.assertNotIn("value=", campo)
        # Firefox restaura los hidden al recargar: sin esto podría guardarse una moto que no se ve.
        self.assertIn('autocomplete="off"', campo)
        self.assertNotRegex(html, r'<select[^>]*name="moto"')

    def test_alta_sin_moto_oculta_la_fila_elegida_y_muestra_el_campo_de_busqueda(self):
        html = self.client.get(reverse("servicios:create")).content.decode()

        self.assertIn('<div class="moto-elegida" data-moto-elegida hidden>', html)
        self.assertIn('<div class="moto-campo" data-moto-campo>', html)

    def test_el_campo_q_de_la_busqueda_sin_js_queda_fuera_del_formulario_del_servicio(self):
        html = self.client.get(reverse("servicios:create")).content.decode()

        formulario = buscar(html, r'<form method="post" novalidate>.*?</form>')
        self.assertNotIn('id="moto-busqueda-sin-js"', formulario)
        self.assertIn('form="moto-busqueda-sin-js"', formulario)
        self.assertEqual(html.count('id="moto-busqueda-sin-js"'), 1)

    def test_alta_con_moto_precargada_muestra_la_fila_elegida_y_el_contexto(self):
        response = self.client.get(reverse("servicios:create"), {"moto": self.moto.pk})
        html = response.content.decode()

        self.assertIn(f'value="{self.moto.pk}"', self.campo_oculto(html))
        self.assertIn('id="id_moto"', self.campo_oculto(html))
        self.assertIn('<div class="moto-elegida" data-moto-elegida>', html)
        self.assertIn('<div class="moto-campo" data-moto-campo hidden>', html)
        resumen = buscar(html, r'data-moto-resumen>.*?</div>')
        for texto in ("AF123XY", "Honda Tornado", "Carlos González"):
            with self.subTest(texto=texto):
                self.assertIn(texto, resumen)
        self.assertRegex(
            html,
            r'<div id="moto-contexto" data-moto-resumen>\s*<span class="moto-resumen moto-resumen--tarjeta"[^>]*data-kilometraje-actual="10000"',
        )

    def test_precarga_fuera_de_rango_o_de_cliente_archivado_devuelve_404(self):
        for moto in ("99999999999999999999", self.moto_cliente_archivado.pk):
            with self.subTest(moto=moto):
                response = self.client.get(reverse("servicios:create"), {"moto": moto})
                self.assertEqual(response.status_code, 404)

    def test_error_en_otro_campo_conserva_la_moto_elegida(self):
        response = self.client.post(
            reverse("servicios:create"), self.datos_servicio(fecha="")
        )
        html = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("fecha", response.context["form"].errors)
        self.assertIn(f'value="{self.moto.pk}"', self.campo_oculto(html))
        self.assertIn('<div class="moto-elegida" data-moto-elegida>', html)
        self.assertIn('<div class="moto-campo" data-moto-campo hidden>', html)
        self.assertIn("Honda Tornado", buscar(html, r'data-moto-resumen>.*?</div>'))
        self.assertNotIn('id="moto-error"', html)
        self.assertNotIn("aria-invalid", self.combobox(html))

    def test_moto_invalida_por_post_vuelve_con_el_error_asociado_al_buscador(self):
        invalidas = {
            "texto": "abc",
            "inexistente": 999999,
            "fuera de rango": "99999999999999999999",
            "archivada": self.moto_archivada.pk,
            "de cliente archivado": self.moto_cliente_archivado.pk,
            "vacia": "",
        }
        for nombre, valor in invalidas.items():
            with self.subTest(caso=nombre):
                response = self.client.post(
                    reverse("servicios:create"), self.datos_servicio(moto=valor)
                )
                html = response.content.decode()

                self.assertEqual(response.status_code, 200)
                self.assertFalse(Servicio.objects.exists())
                combobox = self.combobox(html)
                self.assertIn('aria-invalid="true"', combobox)
                self.assertIn('aria-describedby="moto-ayuda moto-error"', combobox)
                mensaje = (
                    "Elegí la moto del servicio."
                    if valor == ""
                    else "Esa moto no está disponible. Buscala de nuevo."
                )
                self.assertRegex(
                    html,
                    rf'<div id="moto-error"[^>]*>\s*<div>{re.escape(mensaje)}</div>',
                )
                self.assertIn('<div class="moto-campo" data-moto-campo>', html)
                self.assertIn(
                    '<div class="moto-elegida" data-moto-elegida hidden>', html
                )

    def test_alta_por_post_con_la_moto_elegida_crea_el_servicio(self):
        response = self.client.post(reverse("servicios:create"), self.datos_servicio())

        servicio = Servicio.objects.get()
        self.assertRedirects(
            response, reverse("servicios:detail", args=(servicio.pk,))
        )
        self.assertEqual(servicio.moto, self.moto)
        self.assertEqual(servicio.creado_por, self.usuario)

    def test_edicion_no_muestra_el_buscador_de_moto(self):
        servicio = Servicio.objects.create(
            moto=self.moto, fecha=date.today(), creado_por=self.usuario
        )

        response = self.client.get(reverse("servicios:update", args=(servicio.pk,)))

        self.assertContains(response, "Honda")
        self.assertNotContains(response, 'id="moto-buscar"')
        self.assertNotContains(response, "moto-busqueda-sin-js")
        self.assertNotContains(response, 'name="moto"')

    def test_alta_exige_login(self):
        self.client.logout()

        response = self.client.get(reverse("servicios:create"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
