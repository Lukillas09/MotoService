from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Core"

    def ready(self):
        from .supabase import al_terminar_migrate

        # Cada migrate (también el de las migraciones futuras) deja cerrada la
        # Data API de Supabase. Ver apps/core/supabase.py.
        post_migrate.connect(al_terminar_migrate, dispatch_uid="core.cerrar_data_api")
