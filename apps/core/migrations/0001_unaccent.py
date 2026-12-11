from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


def comprobar_unaccent(apps, schema_editor):
    """Falla la migración (y por lo tanto el arranque) si unaccent no responde.

    Se ejecuta con la misma conexión y el mismo rol que usará la aplicación, así
    que detecta una extensión instalada en un esquema fuera del search_path antes
    de publicar una búsqueda que devolvería error 500.
    """
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT unaccent('Pérez')")
        resultado = cursor.fetchone()[0]
    if resultado != "Perez":
        raise RuntimeError(
            "La extensión unaccent de PostgreSQL no devolvió el resultado esperado."
        )


class Migration(migrations.Migration):
    dependencies = []

    operations = [
        UnaccentExtension(),
        migrations.RunPython(comprobar_unaccent, migrations.RunPython.noop),
    ]
