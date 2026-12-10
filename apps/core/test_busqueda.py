from datetime import date
from io import StringIO
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio

en_postgresql = skipUnless(
    connection.vendor == "postgresql",
    "unaccent es una extensión de PostgreSQL; en SQLite la búsqueda distingue tildes.",
)


class DatosDeBusqueda(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.jose = Cliente.objects.create(nombre="José", apellido="Pérez", telefono="260 4111111")
        cls.lucia = Cliente.objects.create(nombre="Lucía", apellido="Muñoz", telefono="260 4222222")
        cls.moto = Moto.objects.create(
            cliente=cls.jose, patente="AF123XY", marca="Honda", modelo="Fénix"
        )
        cls.servicio = Servicio.objects.create(
            moto=cls.moto,
            fecha=date(2026, 9, 1),
            observaciones="Revisión de frenos",
            trabajos_adicionales="Alineación",
        )
        MantenimientoRealizado.objects.create(
            servicio=cls.servicio,
            tipo_mantenimiento=TipoMantenimiento.objects.get(nombre="Cambio de aceite"),
        )

    def setUp(self):
        self.client.force_login(self.usuario)


@en_postgresql
class BusquedaSinTildesEnPostgreSQLTests(DatosDeBusqueda):
    def test_clientes_se_encuentran_sin_escribir_las_tildes(self):
        for termino in ("perez", "PEREZ", "pérez", "jose", "munoz", "Muñoz", "lucia"):
            with self.subTest(termino=termino):
                esperado = self.lucia if termino.lower() in ("munoz", "muñoz", "lucia") else self.jose
                self.assertEqual(list(Cliente.objects.buscar(termino)), [esperado])

    def test_un_nombre_guardado_sin_tilde_se_encuentra_escribiendola(self):
        sin_tilde = Cliente.objects.create(nombre="Ramon", apellido="Gomez")

        self.assertEqual(list(Cliente.objects.buscar("Ramón")), [sin_tilde])

    def test_varias_palabras_combinan_con_y(self):
        self.assertEqual(list(Cliente.objects.buscar("jose perez")), [self.jose])
        self.assertEqual(list(Cliente.objects.buscar("jose munoz")), [])

    def test_motos_se_encuentran_por_el_nombre_del_cliente_y_por_su_modelo_sin_tildes(self):
        self.assertEqual(list(Moto.objects.buscar("perez")), [self.moto])
        self.assertEqual(list(Moto.objects.buscar("fenix")), [self.moto])

    def test_servicios_se_encuentran_por_cliente_observaciones_trabajos_y_mantenimiento(self):
        for termino in ("perez", "revision", "alineacion", "frenos"):
            with self.subTest(termino=termino):
                self.assertEqual(list(Servicio.objects.buscar(termino)), [self.servicio])

    def test_las_pantallas_encuentran_sin_tildes(self):
        listado = self.client.get(reverse("clientes:list"), {"q": "perez"})
        global_ = self.client.get(reverse("core:search"), {"q": "perez"})

        self.assertContains(listado, "José Pérez")
        self.assertNotContains(listado, "Lucía Muñoz")
        self.assertContains(global_, "José Pérez")

    def test_el_telefono_y_la_patente_siguen_funcionando(self):
        self.assertEqual(list(Cliente.objects.buscar("4111111")), [self.jose])
        self.assertEqual(list(Moto.objects.buscar("af-123-xy")), [self.moto])


class BusquedaConTildeExactaTests(DatosDeBusqueda):
    """Vale en SQLite y en PostgreSQL: escribir la tilde nunca deja de funcionar."""

    def test_buscar_con_la_tilde_original_encuentra(self):
        self.assertEqual(list(Cliente.objects.buscar("Pérez")), [self.jose])
        self.assertEqual(list(Cliente.objects.buscar("muñoz")), [self.lucia])
        self.assertEqual(list(Moto.objects.buscar("Fénix")), [self.moto])
        self.assertEqual(list(Servicio.objects.buscar("Revisión")), [self.servicio])


class AyudanteDeBusquedaTests(TestCase):
    def test_usa_unaccent_solo_en_postgresql(self):
        from apps.core.busqueda import texto_contiene

        condicion = texto_contiene("nombre", "perez")
        esperado = (
            "nombre__unaccent__icontains"
            if connection.vendor == "postgresql"
            else "nombre__icontains"
        )

        self.assertEqual(condicion.children, [(esperado, "perez")])


@en_postgresql
class VerificarBaseConUnaccentTests(TestCase):
    def test_pasa_cuando_la_extension_esta_instalada(self):
        salida = StringIO()

        call_command("verificar_base", stdout=salida)

        self.assertIn("La base de datos responde.", salida.getvalue())

    def test_falla_con_un_mensaje_claro_si_se_restauro_sin_la_extension(self):
        # Escenario real: un dump con --schema=public no lleva la extensión, pero
        # django_migrations ya marca la migración como aplicada.
        with connection.cursor() as cursor:
            cursor.execute("DROP EXTENSION unaccent")

        with self.assertRaises(CommandError) as error:
            call_command("verificar_base")

        self.assertIn("unaccent", str(error.exception))
        self.assertIn("CREATE EXTENSION IF NOT EXISTS unaccent", str(error.exception))
