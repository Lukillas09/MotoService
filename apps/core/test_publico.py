"""Lo que ve alguien de afuera: indexación, vista previa al compartir y CSP."""

import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


class RobotsTests(TestCase):
    meta = '<meta name="robots" content="noindex, nofollow">'

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username="mecanico", password="x")

    def test_login_y_dashboard_piden_no_indexar(self):
        self.assertContains(self.client.get(reverse("login")), self.meta, html=True)

        self.client.force_login(self.usuario)

        self.assertContains(self.client.get(reverse("core:dashboard")), self.meta, html=True)

    def test_paginas_de_error_y_offline_piden_no_indexar(self):
        for url, estado in (("/offline/", 200), ("/no-existe/", 404)):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, self.meta, status_code=estado, html=True)


class OpenGraphTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username="mecanico", password="x")

    def meta(self, propiedad, contenido):
        return f'<meta property="{propiedad}" content="{contenido}">'

    def test_login_describe_la_app_con_urls_absolutas(self):
        response = self.client.get(reverse("login"))

        for propiedad, contenido in (
            ("og:title", "MotoService"),
            (
                "og:description",
                "Gestión simple para taller de motos: clientes, motos, services "
                "y avisos de mantenimiento.",
            ),
            ("og:type", "website"),
            ("og:locale", "es_AR"),
            ("og:site_name", "MotoService"),
            ("og:url", f"http://testserver{reverse('login')}"),
            ("og:image", f"http://testserver{static('icons/icon-512.png')}"),
            ("og:image:width", "512"),
            ("og:image:height", "512"),
            ("og:image:alt", "Ícono de MotoService"),
        ):
            with self.subTest(propiedad=propiedad):
                self.assertContains(response, self.meta(propiedad, contenido), html=True)
        self.assertContains(response, '<meta name="twitter:card" content="summary">', html=True)

    def test_og_url_no_repite_el_query_string(self):
        response = self.client.get(reverse("login"), {"next": "/clientes/"})

        self.assertContains(
            response,
            self.meta("og:url", f"http://testserver{reverse('login')}"),
            html=True,
        )

    def test_las_paginas_privadas_no_tienen_vista_previa(self):
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertNotContains(response, 'property="og:')
        self.assertNotContains(response, "twitter:card")

    def test_sin_request_no_arma_urls(self):
        # Así se renderiza el aviso de límite de intentos.
        contenido = render_to_string(
            "registration/auth_rate_limited.html", {"force_public_layout": True}
        )

        self.assertNotIn('property="og:', contenido)


class PlantillasSinCodigoEnLineaTests(SimpleTestCase):
    """La CSP usa script-src 'self': un script o handler en línea no se ejecuta."""

    def test_ninguna_plantilla_tiene_scripts_ni_handlers_en_linea(self):
        plantillas = list((settings.BASE_DIR / "templates").rglob("*.html"))
        self.assertTrue(plantillas)
        for plantilla in plantillas:
            with self.subTest(plantilla=str(plantilla.relative_to(settings.BASE_DIR))):
                # Sin las marcas de Django, cuyos ">" cortarían la lectura de una etiqueta.
                html = re.sub(
                    r"\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}",
                    " ",
                    plantilla.read_text(encoding="utf-8"),
                )
                for script in re.findall(r"<script\b[^>]*>", html, re.IGNORECASE):
                    self.assertRegex(script, r'\ssrc=|type="application/json"')
                # El separador antes de "on" deja afuera data-on... y hx-on.
                self.assertIsNone(
                    re.search(r"""<[a-z][^<>]*[\s"'/]on[a-z]+\s*=""", html, re.IGNORECASE)
                )
