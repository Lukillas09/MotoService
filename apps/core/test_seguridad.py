import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.usuarios.roles import GRUPO_PROPIETARIO
from config.settings.base import env_opcion


# Literal a propósito: comparar contra settings dejaría pasar un error de tipeo.
CSP_ESPERADA = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "manifest-src 'self'; worker-src 'self'; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
)
PERMISSIONS_POLICY_ESPERADA = (
    "camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()"
)


class CabecerasSeguridadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.propietario = get_user_model().objects.create_user(
            username="dueno-seguridad",
            password="clave-segura",
            email="dueno-seguridad@example.com",
        )
        cls.propietario.groups.add(Group.objects.create(name=GRUPO_PROPIETARIO))

    def setUp(self):
        self.client.force_login(self.propietario)

    def assert_cabeceras_comunes(self, response):
        self.assertEqual(response["Permissions-Policy"], PERMISSIONS_POLICY_ESPERADA)
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")

    def assert_cabeceras(self, response):
        self.assertEqual(response["Content-Security-Policy"], CSP_ESPERADA)
        self.assertNotIn("Content-Security-Policy-Report-Only", response)
        self.assert_cabeceras_comunes(response)

    def test_cabeceras_en_paginas_publicas_privadas_y_no_encontradas(self):
        for ruta, estado, cliente in (
            (reverse("core:dashboard"), 200, self.client),
            (reverse("login"), 200, Client()),
            ("/no-existe/", 404, self.client),
            ("/offline/", 200, Client()),
            ("/service-worker.js", 200, Client()),
            ("/robots.txt", 200, Client()),
        ):
            with self.subTest(ruta=ruta):
                response = cliente.get(ruta)

                self.assertEqual(response.status_code, estado)
                self.assert_cabeceras(response)

    def test_cabeceras_en_un_error_500(self):
        cliente = Client(raise_request_exception=False)
        with (
            patch("apps.core.views.connection") as conexion,
            self.assertLogs("django.request", level="ERROR"),
        ):
            conexion.cursor.side_effect = RuntimeError("falla forzada")
            response = cliente.get("/healthz/")

        self.assertEqual(response.status_code, 500)
        self.assert_cabeceras(response)

    def test_cabeceras_en_una_descarga_csv(self):
        response = self.client.get(reverse("exportaciones:clientes_csv"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assert_cabeceras(response)

    @override_settings(CSP_MODO="report-only")
    def test_modo_report_only_manda_solo_la_cabecera_de_reporte(self):
        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(
            response["Content-Security-Policy-Report-Only"], CSP_ESPERADA
        )
        self.assertNotIn("Content-Security-Policy", response)
        self.assert_cabeceras_comunes(response)

    @override_settings(CSP_MODO="off")
    def test_modo_off_quita_solo_la_csp(self):
        response = self.client.get(reverse("core:dashboard"))

        self.assertNotIn("Content-Security-Policy", response)
        self.assertNotIn("Content-Security-Policy-Report-Only", response)
        self.assert_cabeceras_comunes(response)


class RobotsTxtTests(TestCase):
    def test_responde_sin_login_bloqueando_todo_y_cacheable(self):
        response = self.client.get(reverse("robots"))

        self.assertEqual(reverse("robots"), "/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        self.assertEqual(response.content, b"User-agent: *\nDisallow: /\n")
        self.assertIn("public", response["Cache-Control"])
        self.assertIn("max-age=86400", response["Cache-Control"])

    def test_solo_acepta_lecturas(self):
        self.assertEqual(self.client.post("/robots.txt").status_code, 405)


class ConfiguracionSeguridadTests(SimpleTestCase):
    def cargar_settings(self, codigo="import django; django.setup()", **variables):
        return subprocess.run(
            [sys.executable, "-c", codigo],
            cwd=Path(settings.BASE_DIR),
            env={**os.environ, **variables},
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

    def test_env_opcion_normaliza_y_usa_el_default_si_esta_vacio(self):
        opciones = ("enforce", "report-only", "off")
        for valor, esperado in (
            ("enforce", "enforce"),
            (" Report-Only ", "report-only"),
            ("OFF", "off"),
            ("", "enforce"),
            ("   ", "enforce"),
        ):
            with self.subTest(valor=valor):
                with patch.dict(os.environ, {"TEST_OPCION": valor}):
                    self.assertEqual(
                        env_opcion("TEST_OPCION", "enforce", opciones), esperado
                    )

        with patch.dict(os.environ):
            os.environ.pop("TEST_OPCION", None)
            self.assertEqual(env_opcion("TEST_OPCION", "off", opciones), "off")

        with patch.dict(os.environ, {"TEST_OPCION": "apagado"}):
            with self.assertRaisesMessage(
                ImproperlyConfigured, "TEST_OPCION must be one of"
            ):
                env_opcion("TEST_OPCION", "enforce", opciones)

    def test_csp_modo_invalido_impide_cargar_los_settings(self):
        resultado = self.cargar_settings(
            DJANGO_SETTINGS_MODULE="config.settings.development",
            DATABASE_URL="sqlite:///:memory:",
            CSP_MODO="apagado",
        )

        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("CSP_MODO must be one of", resultado.stderr)

    def test_produccion_pone_las_cabeceras_antes_de_whitenoise(self):
        resultado = self.cargar_settings(
            "import json, django; django.setup(); "
            "from django.conf import settings; "
            "print(json.dumps(settings.MIDDLEWARE))",
            DJANGO_SETTINGS_MODULE="config.settings.production",
            SECRET_KEY="test-only-secret-key",
            DATABASE_URL="postgresql://test:test@localhost:5432/test",
            ALLOWED_HOSTS="motoservice.example.test",
            BREVO_API_KEY="test-only-brevo-api-key",
            BREVO_FROM_EMAIL="brevo@example.test",
            BREVO_FROM_NAME="MotoService",
        )

        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        middleware = json.loads(resultado.stdout.strip().splitlines()[-1])
        self.assertEqual(
            middleware[:3],
            [
                "django.middleware.security.SecurityMiddleware",
                "apps.core.middleware.CabecerasSeguridadMiddleware",
                "whitenoise.middleware.WhiteNoiseMiddleware",
            ],
        )
