from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado
from apps.motos.models import Moto

LARGO_MAXIMO_BUSQUEDA = 100  # MotoQuerySet.buscar arma un OR por palabra: un texto enorme rompe SQLite.
KILOMETRAJE_MAXIMO_PANEL = 9_999_999
FECHA_MINIMA_PANEL = date(2000, 1, 1)


def kilometraje_menor_sin_confirmar(servicio, moto, kilometraje, confirmado):
    """Un kilometraje menor al último de la moto exige confirmación explícita.

    Al editar, sólo cuenta si el kilometraje del servicio cambió: un valor
    histórico que ya estaba guardado no se vuelve a confirmar.
    """
    if not moto or kilometraje is None or moto.kilometraje_actual is None:
        return False
    cambio = not servicio.pk or kilometraje != servicio.kilometraje
    return bool(kilometraje < moto.kilometraje_actual and cambio and not confirmado)


def leer_referencias_panel(kilometraje, fecha, hoy=None):
    """Kilometraje y fecha del panel "Próximos cambios", tal como llegan del navegador.

    Lo que no sea un entero >= 0 razonable o una fecha ISO entre 2000 y hoy + 366 días
    se ignora (``None``): el panel se calcula igual y nunca falla por un dato a medio escribir.
    """
    hoy = hoy or timezone.localdate()
    texto_km = str(kilometraje or "").strip()
    km = None
    # La longitud se mira antes de int(): un texto larguísimo de dígitos no debe llegar a convertirse.
    if texto_km.isascii() and texto_km.isdigit() and len(texto_km) <= 12:
        km = int(texto_km)
        if km > KILOMETRAJE_MAXIMO_PANEL:
            km = None
    try:
        fecha_leida = date.fromisoformat(str(fecha or "").strip())
    except (ValueError, OverflowError):
        fecha_leida = None
    if fecha_leida and not FECHA_MINIMA_PANEL <= fecha_leida <= hoy + timedelta(days=366):
        fecha_leida = None
    return km, fecha_leida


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
