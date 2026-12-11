from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction
from django.db.migrations.recorder import MigrationRecorder


MIGRACION_UNACCENT = ("core", "0001_unaccent")


class Command(BaseCommand):
    help = (
        "Comprueba con SELECT 1 que la base responde y, en PostgreSQL, que la "
        "extensión unaccent siga instalada. Se ejecuta antes de migrate al "
        "arrancar para fallar rápido y con un mensaje claro."
    )

    def handle(self, *args, **options):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError as error:
            # Sin el mensaje original: puede incluir host, usuario o la URL.
            raise CommandError(
                "La base de datos no responde "
                f"(error_type={type(error).__name__}). Revisá que el proyecto "
                "de Supabase no esté pausado y que DATABASE_URL use el pooler "
                "en modo Session (*.pooler.supabase.com, puerto 5432)."
            ) from None
        self._verificar_unaccent()
        self.stdout.write(self.style.SUCCESS("La base de datos responde."))

    def _verificar_unaccent(self):
        """Detecta una base restaurada sin la extensión.

        Un dump con ``--schema=public`` no lleva las extensiones, pero la tabla
        django_migrations sí: ``migrate`` daría por aplicada la migración y la
        búsqueda fallaría con error 500. En el primer arranque la migración todavía
        no figura como aplicada (la crea ``migrate`` enseguida), así que no se
        comprueba nada.
        """
        if connection.vendor != "postgresql":
            return
        if MIGRACION_UNACCENT not in MigrationRecorder(connection).applied_migrations():
            return
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("SELECT unaccent('é')")
                cursor.fetchone()
        except DatabaseError:
            raise CommandError(
                "Falta la extensión unaccent de PostgreSQL: la búsqueda sin tildes "
                "fallaría. Ejecutá en esta base: CREATE EXTENSION IF NOT EXISTS "
                "unaccent;  (ver docs/backups.md, sección de restauración)."
            ) from None
