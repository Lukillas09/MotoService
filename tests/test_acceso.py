"""Matriz de acceso: quién puede entrar a cada ruta y a dónde se redirige a un anónimo.

Complementa los ``test_todas_las_vistas_requieren_login`` de cada app (que siguen
siendo la prueba de cada vista) con una red global: una ruta nueva que quede
pública sin figurar en ``PUBLICAS`` rompe este archivo.
"""

import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import TestCase, override_settings
from django.urls import get_resolver


# Rutas que un anónimo puede abrir (200). Todo lo demás exige iniciar sesión.
PUBLICAS = {
    "accounts/login/",
    "accounts/password-reset/",
    "accounts/password-reset/done/",
    "accounts/reset/<uidb64>/<token>/",
    "accounts/reset/done/",
    "healthz/",
    "offline/",
    "service-worker.js",
    "robots.txt",
}
# El cierre de sesión es POST: se verifica aparte, con su destino exacto.
SIN_MATRIZ = {"accounts/logout/"}
# Las rutas bajo estos prefijos son sólo del Propietario (un Usuario recibe 403).
SOLO_PROPIETARIO = ("usuarios/", "exportaciones/", "mantenimientos/configuracion/")

REEMPLAZOS = {"int": "1", "slug": "primeros-pasos", "str": "x"}


def rutas_de_la_aplicacion():
    """Todas las rutas del proyecto (menos el admin), tal como se declaran."""
    rutas = []

    def recorrer(patrones, prefijo=""):
        for patron in patrones:
            tramo = str(patron.pattern)
            if hasattr(patron, "url_patterns"):
                recorrer(patron.url_patterns, prefijo + tramo)
            else:
                rutas.append(prefijo + tramo)

    recorrer(get_resolver().url_patterns)
    return sorted(ruta for ruta in rutas if not ruta.startswith("admin/"))


def url_de(ruta):
    return "/" + re.sub(
        r"<(?:(\w+):)?\w+>", lambda m: REEMPLAZOS[m.group(1) or "str"], ruta
    )


class MatrizDeAccesoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.usuario = User.objects.create_user(username="operario", password="x")
        cls.propietario = User.objects.create_superuser(
            username="duenio", password="x", email="duenio@example.test"
        )

    def test_la_lista_de_publicas_solo_nombra_rutas_que_existen(self):
        existentes = set(rutas_de_la_aplicacion())

        self.assertEqual(PUBLICAS - existentes, set())
        self.assertEqual(SIN_MATRIZ - existentes, set())

    def test_un_anonimo_solo_entra_a_las_rutas_publicas(self):
        for ruta in rutas_de_la_aplicacion():
            if ruta in SIN_MATRIZ:
                continue
            with self.subTest(ruta=ruta):
                response = self.client.get(url_de(ruta))
                if ruta in PUBLICAS:
                    self.assertEqual(response.status_code, 200)
                else:
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(
                        response["Location"].startswith("/accounts/login/?next="),
                        response["Location"],
                    )

    def test_un_usuario_comun_recibe_403_en_las_rutas_del_propietario(self):
        self.client.force_login(self.usuario)

        for ruta in rutas_de_la_aplicacion():
            if ruta.startswith(SOLO_PROPIETARIO):
                with self.subTest(ruta=ruta):
                    self.assertEqual(self.client.get(url_de(ruta)).status_code, 403)

    def test_ninguna_ruta_responde_error_de_servidor_al_propietario(self):
        self.client.force_login(self.propietario)

        for ruta in rutas_de_la_aplicacion():
            with self.subTest(ruta=ruta):
                self.assertLess(self.client.get(url_de(ruta)).status_code, 500)

    def test_destinos_de_redireccion_de_un_anonimo(self):
        # Fijados antes de activar LoginRequiredMiddleware: el admin debe seguir
        # mandando a su propio login y el cierre de sesión no debe pasar por el
        # login con ?next=.
        casos = (
            ("get", "/admin/", 302, "/admin/login/?next=/admin/"),
            ("get", "/admin/jsi18n/", 302, "/admin/login/?next=/admin/jsi18n/"),
            ("get", "/admin/password_change/", 302, "/admin/login/?next=/admin/password_change/"),
            ("get", "/admin/login/", 200, None),
            ("get", "/admin/logout/", 302, "/admin/"),
            ("post", "/admin/logout/", 302, "/admin/"),
            ("get", "/accounts/reset/x/x/", 200, None),
            ("get", "/accounts/password-reset/done/", 200, None),
            ("get", "/accounts/reset/done/", 200, None),
            ("post", "/accounts/logout/", 302, "/accounts/login/"),
            ("get", "/", 302, "/accounts/login/?next=/"),
        )

        for metodo, url, estado, destino in casos:
            with self.subTest(metodo=metodo, url=url):
                response = getattr(self.client, metodo)(url)
                self.assertEqual(response.status_code, estado)
                if destino is not None:
                    self.assertEqual(response["Location"], destino)


@override_settings(ROOT_URLCONF="tests.urls_acceso")
class PorDefectoPrivadoTests(TestCase):
    def test_una_vista_sin_proteccion_queda_privada(self):
        response = self.client.get("/olvidada/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/accounts/login/?next=/olvidada/")

    def test_una_vista_marcada_como_publica_sigue_publica(self):
        response = self.client.get("/publica/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "publica")

    def test_una_vista_publica_no_toca_la_sesion(self):
        # El healthcheck y el login deben responder aunque la base esté caída: el
        # middleware no puede cargar la sesión antes de saber que la vista es pública.
        with patch(
            "django.contrib.auth.middleware.get_user",
            side_effect=OperationalError("base no disponible"),
        ):
            response = self.client.get("/publica/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Cookie", response.get("Vary", ""))

    def test_una_persona_autenticada_ve_la_vista_sin_proteccion(self):
        usuario = get_user_model().objects.create_user(username="operario", password="x")
        self.client.force_login(usuario)

        self.assertContains(self.client.get("/olvidada/"), "dato privado")
