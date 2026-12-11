from django.db import connection
from django.db.models import Q


def texto_contiene(campo, valor):
    """``Q`` de "el campo contiene el valor", sin distinguir mayúsculas.

    En PostgreSQL tampoco distingue tildes ("perez" encuentra "Pérez"), con la
    extensión ``unaccent`` que crea ``apps/core/migrations/0001_unaccent.py``. En
    SQLite (sólo desarrollo local) no existe y la búsqueda distingue tildes.
    """
    comparacion = "unaccent__icontains" if connection.vendor == "postgresql" else "icontains"
    return Q(**{f"{campo}__{comparacion}": valor})
