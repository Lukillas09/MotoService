import re
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.forms import ServicioForm
from apps.servicios.models import Servicio

MENSAJE_OTRO_SIN_TEXTO = (
    "Contá qué trabajo hiciste en «Otros trabajos realizados» o desmarcá «Otro»."
)
TEXTO = "Reparación del arranque eléctrico"


def buscar(html, patron):
    coincidencia = re.search(patron, html, re.S)
    assert coincidencia, f"no aparece {patron!r} en la página"
    return coincidencia.group(0)


def input_por_id(html, id_):
    return buscar(html, rf'<input[^>]*id="{id_}"[^>]*>')


def textarea_trabajos(html):
    return buscar(html, r'<textarea[^>]*name="trabajos_adicionales"[^>]*>')


def asterisco_requerido(html):
    return buscar(html, r"<span[^>]*data-otro-requerido[^>]*>")


def esta_oculto(etiqueta):
    return re.search(r"\shidden[\s>]", etiqueta) is not None


class OtroTrabajoBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.cliente = Cliente.objects.create(nombre="Carlos", apellido="González")
        cls.moto = Moto.objects.create(
            cliente=cls.cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=10000,
        )
        cls.aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        cls.filtro = TipoMantenimiento.objects.get(nombre="Filtro de aceite")

    def datos(self, **cambios):
        datos = {
            "moto": self.moto.pk,
            "fecha": date.today().isoformat(),
            "kilometraje": 12000,
            "estado": Servicio.Estado.FINALIZADO,
            "mantenimientos": [],
            "trabajos_adicionales": "",
            "observaciones": "",
            "precio_total": "",
        }
        datos.update(cambios)
        return datos


class OtroTrabajoFormularioTests(OtroTrabajoBase):
    def test_otro_sin_texto_da_error_en_trabajos_adicionales(self):
        for nombre, texto in (("vacio", ""), ("solo espacios", "   \n  ")):
            with self.subTest(caso=nombre):
                form = ServicioForm(
                    data=self.datos(otro_trabajo="on", trabajos_adicionales=texto)
                )

                self.assertFalse(form.is_valid())
                self.assertEqual(
                    form.errors["trabajos_adicionales"], [MENSAJE_OTRO_SIN_TEXTO]
                )
                self.assertEqual(
                    form.fields["trabajos_adicionales"].widget.attrs["aria-required"],
                    "true",
                )

    def test_otro_con_texto_es_valido(self):
        form = ServicioForm(
            data=self.datos(otro_trabajo="on", trabajos_adicionales=TEXTO)
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_sin_otro_no_exige_texto_ni_marca_el_campo_como_requerido(self):
        form = ServicioForm(data=self.datos(mantenimientos=[self.aceite.pk]))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertNotIn("aria-required", form.fields["trabajos_adicionales"].widget.attrs)

    def test_la_casilla_apunta_al_textarea_de_otros_trabajos(self):
        form = ServicioForm()

        self.assertEqual(
            form.fields["otro_trabajo"].widget.attrs["data-otro-trabajo"],
            "id_trabajos_adicionales",
        )

    def test_otro_con_texto_inicial_en_edicion_viene_marcada(self):
        con_texto = Servicio.objects.create(moto=self.moto, trabajos_adicionales=TEXTO)
        sin_texto = Servicio.objects.create(moto=self.moto)

        self.assertTrue(ServicioForm(instance=con_texto).initial["otro_trabajo"])
        self.assertFalse(ServicioForm(instance=sin_texto).initial["otro_trabajo"])

    def test_otro_con_texto_en_edicion_marca_el_textarea_como_requerido(self):
        servicio = Servicio.objects.create(moto=self.moto, trabajos_adicionales=TEXTO)

        form = ServicioForm(instance=servicio)

        self.assertEqual(
            form.fields["trabajos_adicionales"].widget.attrs["aria-required"], "true"
        )


class OtroTrabajoGuardadoTests(OtroTrabajoBase):
    def setUp(self):
        self.client.force_login(self.usuario)

    def test_otro_con_texto_guarda_el_detalle(self):
        response = self.client.post(
            reverse("servicios:create"),
            self.datos(
                mantenimientos=[self.aceite.pk],
                otro_trabajo="on",
                trabajos_adicionales=TEXTO,
            ),
        )

        servicio = Servicio.objects.get()
        self.assertRedirects(response, reverse("servicios:detail", args=(servicio.pk,)))
        self.assertEqual(servicio.trabajos_adicionales, TEXTO)
        self.assertEqual(servicio.mantenimientos_realizados.count(), 1)

    def test_texto_sin_marcar_otro_tambien_se_guarda(self):
        self.client.post(
            reverse("servicios:create"),
            self.datos(mantenimientos=[self.aceite.pk], trabajos_adicionales=TEXTO),
        )

        self.assertEqual(Servicio.objects.get().trabajos_adicionales, TEXTO)

    def test_solo_otro_con_texto_crea_servicio_sin_mantenimientos(self):
        self.client.post(
            reverse("servicios:create"),
            self.datos(otro_trabajo="on", trabajos_adicionales=TEXTO),
        )

        servicio = Servicio.objects.get()
        self.assertEqual(servicio.trabajos_adicionales, TEXTO)
        self.assertFalse(MantenimientoRealizado.objects.exists())

    def test_otro_no_crea_tipos_de_mantenimiento(self):
        antes = TipoMantenimiento.objects.count()
        self.assertEqual(antes, 11)

        self.client.post(
            reverse("servicios:create"),
            self.datos(otro_trabajo="on", trabajos_adicionales=TEXTO),
        )

        self.assertEqual(TipoMantenimiento.objects.count(), antes)
        self.assertFalse(TipoMantenimiento.objects.filter(nombre__iexact="Otro").exists())

    def test_edicion_con_otro_sin_texto_no_guarda(self):
        servicio = Servicio.objects.create(moto=self.moto, kilometraje=9000)

        response = self.client.post(
            reverse("servicios:update", args=(servicio.pk,)),
            self.datos(kilometraje=9000, otro_trabajo="on", trabajos_adicionales=" "),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, MENSAJE_OTRO_SIN_TEXTO)
        servicio.refresh_from_db()
        self.assertEqual(servicio.trabajos_adicionales, "")


class OtroTrabajoPaginaTests(OtroTrabajoBase):
    def setUp(self):
        self.client.force_login(self.usuario)

    def html_alta(self):
        return self.client.get(reverse("servicios:create")).content.decode()

    def bloque_grilla(self, html):
        return buscar(html, r'<div class="maintenance-checkboxes">.*?</section>')

    def test_alta_exige_login(self):
        self.client.logout()

        response = self.client.get(reverse("servicios:create"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_el_contenedor_de_opciones_queda_dentro_de_maintenance_checkboxes(self):
        html = self.html_alta()

        self.assertRegex(
            html,
            r'<div class="maintenance-checkboxes">\s*<div id="id_mantenimientos">',
        )
        self.assertEqual(html.count('id="id_mantenimientos"'), 1)

    def test_cada_tipo_activo_tiene_su_casilla_con_nombre_valor_e_id(self):
        html = self.html_alta()
        tipos = list(TipoMantenimiento.objects.filter(activo=True).order_by("nombre", "pk"))

        self.assertEqual(len(tipos), 11)
        for indice, tipo in enumerate(tipos):
            with self.subTest(indice=indice):
                casilla = input_por_id(html, f"id_mantenimientos_{indice}")
                self.assertIn('type="checkbox"', casilla)
                self.assertIn('name="mantenimientos"', casilla)
                self.assertIn(f'value="{tipo.pk}"', casilla)
                self.assertNotIn("checked", casilla)
                self.assertIn(
                    f'<label for="id_mantenimientos_{indice}">', html
                )
        self.assertNotIn(f'id="id_mantenimientos_{len(tipos)}"', html)

    def test_la_casilla_otro_es_una_tarjeta_mas_de_la_misma_grilla(self):
        html = self.html_alta()
        bloque = self.bloque_grilla(html)
        tipos = TipoMantenimiento.objects.filter(activo=True).count()

        self.assertEqual(html.count('name="otro_trabajo"'), 1)
        self.assertIn('name="otro_trabajo"', bloque)
        self.assertEqual(bloque.count("<div><label for="), tipos + 1)
        casilla = input_por_id(html, "id_otro_trabajo")
        self.assertIn('type="checkbox"', casilla)
        # Igual que las casillas de mantenimientos: sin clases de Bootstrap para verse idéntica en la grilla.
        self.assertNotIn("class=", casilla)
        self.assertIn('data-otro-trabajo="id_trabajos_adicionales"', casilla)
        self.assertNotIn("checked", casilla)
        self.assertRegex(
            bloque,
            r'<div><label for="id_otro_trabajo"><input[^>]*><svg class="casilla-tilde"[^>]*>.*?</svg>\s*Otro</label></div>\s*</div>\s*</div>',
        )

    def test_cada_casilla_lleva_su_tilde_animado_pegado_al_input(self):
        bloque = self.bloque_grilla(self.html_alta())
        tipos = TipoMantenimiento.objects.filter(activo=True).count()

        self.assertGreater(tipos, 0)
        # El CSS usa `input:checked + .casilla-tilde`: el SVG tiene que ser el hermano que sigue al input.
        pegados = re.findall(r'<input[^>]*type="checkbox"[^>]*><svg class="casilla-tilde"', bloque)
        self.assertEqual(len(pegados), tipos + 1)
        self.assertEqual(bloque.count('class="casilla-tilde"'), tipos + 1)
        self.assertEqual(bloque.count('pathLength="1"'), tipos + 1)

    def test_alta_explica_cuando_marcar_otro(self):
        response = self.client.get(reverse("servicios:create"))

        self.assertContains(response, "Marcá todos los trabajos realizados en esta visita.")
        self.assertContains(response, "Marcá «Otro» si hiciste una reparación")

    def test_alta_muestra_el_asterisco_de_otros_trabajos_oculto(self):
        html = self.html_alta()

        self.assertTrue(esta_oculto(asterisco_requerido(html)))
        self.assertNotIn("aria-required", textarea_trabajos(html))
        self.assertNotIn("aria-invalid", textarea_trabajos(html))

    def test_otro_sin_texto_vuelve_con_el_error_y_conserva_lo_marcado(self):
        response = self.client.post(
            reverse("servicios:create"),
            self.datos(
                mantenimientos=[self.aceite.pk, self.filtro.pk],
                otro_trabajo="on",
                trabajos_adicionales="",
            ),
        )
        html = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Servicio.objects.exists())
        self.assertRegex(
            html,
            rf'<div class="invalid-feedback d-block">{re.escape(MENSAJE_OTRO_SIN_TEXTO)}</div>',
        )
        textarea = textarea_trabajos(html)
        self.assertIn('aria-invalid="true"', textarea)
        self.assertIn('aria-required="true"', textarea)
        self.assertIn("checked", input_por_id(html, "id_otro_trabajo"))
        self.assertFalse(esta_oculto(asterisco_requerido(html)))
        for tipo in (self.aceite, self.filtro):
            with self.subTest(tipo=tipo.nombre):
                casilla = buscar(
                    html,
                    rf'<input[^>]*name="mantenimientos"[^>]*value="{tipo.pk}"[^>]*>',
                )
                self.assertIn("checked", casilla)
        total_marcadas = len(
            re.findall(r'<input[^>]*name="mantenimientos"[^>]*checked[^>]*>', html)
        )
        self.assertEqual(total_marcadas, 2)

    def test_edicion_con_trabajos_adicionales_trae_otro_marcada(self):
        servicio = Servicio.objects.create(
            moto=self.moto, trabajos_adicionales=TEXTO, creado_por=self.usuario
        )

        html = self.client.get(
            reverse("servicios:update", args=(servicio.pk,))
        ).content.decode()

        self.assertIn("checked", input_por_id(html, "id_otro_trabajo"))
        self.assertFalse(esta_oculto(asterisco_requerido(html)))
        self.assertIn('aria-required="true"', textarea_trabajos(html))

    def test_edicion_sin_trabajos_adicionales_trae_otro_sin_marcar(self):
        servicio = Servicio.objects.create(moto=self.moto, creado_por=self.usuario)

        html = self.client.get(
            reverse("servicios:update", args=(servicio.pk,))
        ).content.decode()

        self.assertNotIn("checked", input_por_id(html, "id_otro_trabajo"))
        self.assertTrue(esta_oculto(asterisco_requerido(html)))
        self.assertNotIn("aria-required", textarea_trabajos(html))
