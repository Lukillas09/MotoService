from unittest import skipUnless
from unittest.mock import patch

from django.core.management.sql import emit_post_migrate_signal
from django.db import connection
from django.test import TestCase

from apps.core.supabase import ROLES_DATA_API, cerrar_data_api

en_postgresql = skipUnless(
    connection.vendor == "postgresql",
    "Los roles y el RLS de Supabase sólo existen en PostgreSQL.",
)

CONCESIONES = """
    SELECT grantee, privilege_type
    FROM information_schema.role_table_grants
    WHERE table_schema = 'public' AND grantee IN ('anon', 'authenticated')
"""
TABLAS_SIN_RLS = """
    SELECT c.relname
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity
"""


def consultar(sql, parametros=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchall()


def ejecutar(sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)


class EnganchePostMigrateTests(TestCase):
    def test_migrate_cierra_la_data_api_una_sola_vez(self):
        # post_migrate se emite una vez por cada app con modelos.
        with patch("apps.core.supabase.cerrar_data_api") as cerrar:
            emit_post_migrate_signal(0, False, "default")

        cerrar.assert_called_once_with("default")


class SinRolesDeSupabaseTests(TestCase):
    def test_sin_los_roles_de_supabase_no_hace_nada(self):
        if connection.vendor == "postgresql":
            if consultar("SELECT 1 FROM pg_roles WHERE rolname IN ('anon', 'authenticated')"):
                self.skipTest("Este cluster ya tiene roles anon/authenticated.")
            antes = consultar(TABLAS_SIN_RLS)

        self.assertFalse(cerrar_data_api())

        if connection.vendor == "postgresql":
            self.assertEqual(consultar(TABLAS_SIN_RLS), antes)


@en_postgresql
class CerrarDataApiPostgreSQLTests(TestCase):
    """CREATE ROLE, GRANT y ALTER DEFAULT PRIVILEGES son transaccionales: el
    rollback de cada test deja el cluster como estaba."""

    def setUp(self):
        puede_crear = consultar(
            "SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = current_user"
        )[0][0]
        if not puede_crear:
            self.skipTest("El rol de la base no puede crear roles.")
        if consultar("SELECT 1 FROM pg_roles WHERE rolname IN ('anon', 'authenticated')"):
            self.skipTest("Este cluster ya tiene roles anon/authenticated.")
        # Lo que Supabase deja armado en una base nueva.
        for rol in ROLES_DATA_API:
            ejecutar(f"CREATE ROLE {rol} NOLOGIN")
        ejecutar("GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated")
        for objeto in ("TABLES", "SEQUENCES", "FUNCTIONS"):
            ejecutar(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON {objeto} "
                "TO anon, authenticated"
            )

    def puede(self, rol, privilegio, tabla):
        return consultar("SELECT has_table_privilege(%s, %s, %s)", [rol, tabla, privilegio])[0][0]

    def test_parte_de_la_situacion_insegura_que_describe_el_issue(self):
        self.assertTrue(consultar(CONCESIONES))
        self.assertTrue(consultar(TABLAS_SIN_RLS))

    def test_quita_los_permisos_y_activa_rls_en_todas_las_tablas(self):
        self.assertTrue(cerrar_data_api())

        self.assertEqual(consultar(CONCESIONES), [])
        self.assertEqual(consultar(TABLAS_SIN_RLS), [])
        for rol in ROLES_DATA_API:
            self.assertFalse(self.puede(rol, "SELECT", "clientes_cliente"))
            self.assertFalse(self.puede(rol, "DELETE", "auth_user"))
            self.assertFalse(self.puede(rol, "INSERT", "django_session"))

    def test_las_tablas_que_cree_una_migracion_futura_quedan_cerradas(self):
        ejecutar("CREATE TABLE public.tabla_vieja (id integer)")
        self.assertTrue(self.puede("anon", "SELECT", "public.tabla_vieja"))

        cerrar_data_api()
        ejecutar("CREATE TABLE public.tabla_nueva (id serial PRIMARY KEY)")

        self.assertFalse(self.puede("anon", "SELECT", "public.tabla_nueva"))
        self.assertFalse(self.puede("authenticated", "INSERT", "public.tabla_nueva"))
        secuencia = consultar(
            "SELECT has_sequence_privilege('anon', 'public.tabla_nueva_id_seq', 'USAGE')"
        )[0][0]
        self.assertFalse(secuencia)

    def test_es_idempotente(self):
        cerrar_data_api()
        self.assertTrue(cerrar_data_api())

        self.assertEqual(consultar(CONCESIONES), [])
        self.assertEqual(consultar(TABLAS_SIN_RLS), [])

    def test_funciona_si_sólo_existe_uno_de_los_roles(self):
        ejecutar("DROP OWNED BY authenticated")
        ejecutar("DROP ROLE authenticated")

        self.assertTrue(cerrar_data_api())

        self.assertEqual(consultar(CONCESIONES), [])

    def test_la_aplicacion_sigue_leyendo_y_escribiendo_como_propietaria(self):
        from apps.clientes.models import Cliente

        cerrar_data_api()
        cliente = Cliente.objects.create(nombre="Marta")

        self.assertEqual(Cliente.objects.get(pk=cliente.pk).nombre, "Marta")
