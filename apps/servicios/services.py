from django.core.exceptions import ValidationError
from django.db import transaction

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado
from apps.motos.models import Moto

LARGO_MAXIMO_BUSQUEDA = 100  # MotoQuerySet.buscar arma un OR por palabra: un texto enorme rompe SQLite.


def kilometraje_menor_sin_confirmar(servicio, moto, kilometraje, confirmado):
    """Un kilometraje menor al último de la moto exige confirmación explícita.

    Al editar, sólo cuenta si el kilometraje del servicio cambió: un valor
    histórico que ya estaba guardado no se vuelve a confirmar.
    """
    if not moto or kilometraje is None or moto.kilometraje_actual is None:
        return False
    cambio = not servicio.pk or kilometraje != servicio.kilometraje
    return bool(kilometraje < moto.kilometraje_actual and cambio and not confirmado)


@transaction.atomic
def guardar_servicio_y_mantenimientos(
    servicio,
    tipos_mantenimiento,
    *,
    creado_por=None,
):
    if servicio._state.adding and creado_por and creado_por.is_authenticated:
        servicio.creado_por = creado_por

    servicio.save()

    tipos_ids = {tipo.pk for tipo in tipos_mantenimiento}
    realizaciones = list(
        MantenimientoRealizado.objects.select_for_update(
            of=("self",),
        )
        .filter(servicio=servicio)
        .select_related("tipo_mantenimiento")
        .order_by("pk")
    )
    realizaciones_a_eliminar = [
        realizacion
        for realizacion in realizaciones
        if realizacion.tipo_mantenimiento_id not in tipos_ids
    ]
    ids_a_eliminar = [realizacion.pk for realizacion in realizaciones_a_eliminar]
    ids_con_seguimiento = set(
        MantenimientoRealizado.objects.filter(
            pk__in=ids_a_eliminar,
            seguimientos__isnull=False,
        ).values_list("pk", flat=True)
    )
    if ids_con_seguimiento:
        nombres = ", ".join(
            realizacion.tipo_mantenimiento.nombre
            for realizacion in realizaciones_a_eliminar
            if realizacion.pk in ids_con_seguimiento
        )
        raise ValidationError(
            {
                "mantenimientos": (
                    "No se pueden quitar mantenimientos con seguimiento de contacto "
                    f"asociado: {nombres}. El seguimiento y su historial deben conservarse."
                )
            }
        )

    if ids_a_eliminar:
        MantenimientoRealizado.objects.filter(pk__in=ids_a_eliminar).delete()

    existentes = {
        realizacion.tipo_mantenimiento_id
        for realizacion in realizaciones
        if realizacion.tipo_mantenimiento_id in tipos_ids
    }
    MantenimientoRealizado.objects.bulk_create(
        [
            MantenimientoRealizado(
                servicio=servicio,
                tipo_mantenimiento_id=tipo_id,
            )
            for tipo_id in tipos_ids - existentes
        ]
    )
    return servicio


def buscar_motos_para_servicio(termino, limite=8):
    """Sugerencias de motos activas para "Nuevo servicio", agrupadas por cliente.

    Devuelve ``None`` (sin consultar) si el término tiene menos de 2 caracteres.
    Hace exactamente 2 consultas: las motos y los clientes sin motos activas.
    """
    termino = (termino or "").strip()[:LARGO_MAXIMO_BUSQUEDA].strip()
    if len(termino) < 2:
        return None

    motos = list(
        Moto.objects.filter(activo=True, cliente__activo=True)
        .select_related("cliente")
        .buscar(termino)
        .ordenar_para_sugerencias(termino)[: limite + 1]
    )
    hay_mas = len(motos) > limite
    motos = motos[:limite]

    # Un dict y no itertools.groupby: las motos de un mismo cliente pueden no ser contiguas
    # (una coincide por patente y otras por nombre) y el grupo se duplicaría.
    grupos = {}
    for moto in motos:
        grupos.setdefault(moto.cliente_id, {"cliente": moto.cliente, "motos": []})[
            "motos"
        ].append(moto)

    clientes_sin_motos = list(
        Cliente.objects.filter(activo=True)
        .buscar(termino)
        .exclude(motos__activo=True)[:3]
    )
    return {
        "termino": termino,
        "grupos": list(grupos.values()),
        "total": len(motos),
        "hay_mas": hay_mas,
        "clientes_sin_motos": clientes_sin_motos,
    }
