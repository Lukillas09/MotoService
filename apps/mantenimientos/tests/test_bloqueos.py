from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.mantenimientos.models import TipoMantenimiento


@skipUnless(
    connection.vendor == "postgresql",
    "SQLite ignora select_for_update: se verifica el SQL que emite PostgreSQL.",
)
class BloqueoDeTiposDeMantenimientoTests(TestCase):
    """Editar, desactivar y restaurar un tipo bloquea su fila (como cliente y moto)."""

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_superuser(
            username="duenio", password="clave-segura"
        )
        cls.tipo = TipoMantenimiento.objects.create(
            nombre="Control de frenos",
            genera_recordatorio=True,
            intervalo_km=8000,
            aviso_km=500,
        )

    def setUp(self):
        self.client.login(username="duenio", password="clave-segura")

    def bloquea_el_tipo(self, nombre_ruta, datos=None):
        with CaptureQueriesContext(connection) as consultas:
            respuesta = self.client.post(
                reverse(nombre_ruta, args=(self.tipo.pk,)), datos or {}
            )
        self.assertEqual(respuesta.status_code, 302)
        return any(
            "mantenimientos_tipomantenimiento" in consulta["sql"]
            and "FOR NO KEY UPDATE" in consulta["sql"]
            for consulta in consultas.captured_queries
        )

    def test_editar_bloquea_el_tipo(self):
        datos = {
            "nombre": "Control de frenos",
            "descripcion": "",
            "activo": "on",
            "genera_recordatorio": "on",
            "intervalo_km": "9000",
            "aviso_dias": "30",
            "aviso_km": "500",
        }

        self.assertTrue(self.bloquea_el_tipo("mantenimientos:tipo_update", datos))
        self.tipo.refresh_from_db()
        self.assertEqual(self.tipo.intervalo_km, 9000)

    def test_desactivar_bloquea_el_tipo(self):
        self.assertTrue(self.bloquea_el_tipo("mantenimientos:tipo_archive"))
        self.tipo.refresh_from_db()
        self.assertFalse(self.tipo.activo)

    def test_restaurar_bloquea_el_tipo(self):
        TipoMantenimiento.objects.filter(pk=self.tipo.pk).update(activo=False)

        self.assertTrue(self.bloquea_el_tipo("mantenimientos:tipo_restore"))
        self.tipo.refresh_from_db()
        self.assertTrue(self.tipo.activo)
