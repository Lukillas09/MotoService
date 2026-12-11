"""Cierra la Data API de Supabase (PostgREST) sobre las tablas de la aplicación.

MotoService usa Supabase sólo como PostgreSQL y Django entra como propietario de
las tablas. Pero Supabase crea los roles ``anon`` y ``authenticated`` y les da
permisos sobre todo lo que se crea en ``public``, y su Data API es pública: con
la URL del proyecto y la *anon key* se podría leer ``auth_user`` o escribir en
``django_session``. Esta función deja las tablas cerradas en cada ``migrate``;
la medida de fondo sigue siendo desactivar la Data API en el panel de Supabase.

Sin esos roles (SQLite, desarrollo, el PostgreSQL del CI) no hace nada.
"""

import logging

from django.apps import apps as django_apps
from django.db import DEFAULT_DB_ALIAS, connections, transaction

logger = logging.getLogger(__name__)

ROLES_DATA_API = ("anon", "authenticated")

TABLAS_SIN_RLS = """
    SELECT c.relname
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relkind IN ('r', 'p')
      AND NOT c.relrowsecurity
      AND pg_get_userbyid(c.relowner) = current_user
    ORDER BY c.relname
"""


def cerrar_data_api(using=DEFAULT_DB_ALIAS):
    """Activa RLS sin políticas y quita permisos a anon/authenticated. Idempotente.

    Devuelve ``False`` si no hay nada que cerrar (otro motor o sin esos roles).
    Si una sentencia falla, la excepción corta ``migrate``: es preferible no
    publicar una versión nueva a dejar los datos del taller expuestos.
    """
    conexion = connections[using]
    if conexion.vendor != "postgresql":
        return False
    comillas = conexion.ops.quote_name
    with transaction.atomic(using=using), conexion.cursor() as cursor:
        cursor.execute(
            "SELECT rolname FROM pg_roles WHERE rolname = ANY(%s) ORDER BY rolname",
            [list(ROLES_DATA_API)],
        )
        roles = [fila[0] for fila in cursor.fetchall()]
        if not roles:
            return False
        destino = ", ".join(comillas(rol) for rol in roles)

        # Sólo las tablas propias que todavía no lo tienen: ENABLE toma un lock
        # exclusivo y la versión anterior sigue atendiendo durante el deploy.
        # Sin FORCE, el propietario (Django) no queda sujeto al RLS.
        cursor.execute(TABLAS_SIN_RLS)
        tablas = [fila[0] for fila in cursor.fetchall()]
        for tabla in tablas:
            cursor.execute(f"ALTER TABLE public.{comillas(tabla)} ENABLE ROW LEVEL SECURITY")

        for objetos in ("TABLES", "SEQUENCES", "FUNCTIONS"):
            cursor.execute(f"REVOKE ALL ON ALL {objetos} IN SCHEMA public FROM {destino}")
            # Sin FOR ROLE: vale para lo que cree el rol que migra, que es el que
            # crea las tablas de las migraciones futuras.
            cursor.execute(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON {objetos} FROM {destino}"
            )
    logger.info(
        "Data API de Supabase cerrada (roles: %s; tablas con RLS nuevo: %d).",
        ", ".join(roles),
        len(tablas),
    )
    return True


def al_terminar_migrate(sender, using=DEFAULT_DB_ALIAS, **kwargs):
    # post_migrate se emite una vez por cada app con modelos; alcanza con la primera.
    primera = next(
        (config for config in django_apps.get_app_configs() if config.models_module), None
    )
    if sender is primera:
        cerrar_data_api(using)
