from decimal import Decimal, InvalidOperation
import unicodedata

from django import template

from apps.core.numeros import formatear_miles


register = template.Library()


@register.simple_tag(takes_context=True)
def url_absoluta(context, ruta=None):
    """URL completa de ``ruta`` o, sin ella, de la página actual sin query string."""
    request = context.get("request")
    if request is None:
        return ""
    return request.build_absolute_uri(ruta or request.path)


@register.filter
def miles(valor):
    if valor is None or valor == "":
        return ""
    try:
        return formatear_miles(valor)
    except (TypeError, ValueError):
        return valor


@register.filter
def dinero(valor):
    if valor is None or valor == "":
        return ""
    try:
        numero = Decimal(str(valor))
        formato = f"{numero:,.2f}"
    except (InvalidOperation, TypeError, ValueError):
        return valor
    formato = formato.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"$ {formato}"


@register.filter
def estado_badge(estado):
    return {
        "ABIERTO": "status-badge status-info",
        "FINALIZADO": "status-badge status-success",
        "CANCELADO": "status-badge status-neutral",
    }.get(estado, "status-badge status-neutral")


@register.filter
def mantenimiento_badge(estado):
    valor = getattr(estado, "value", estado)
    return {
        "VENCIDO": "status-badge status-danger",
        "PROXIMO": "status-badge status-warning",
        "AL_DIA": "status-badge status-calm status-success",
        "SIN_REGISTRO": "status-badge status-calm status-neutral",
        "DATOS_INSUFICIENTES": "status-badge status-calm status-neutral",
    }.get(valor, "status-badge status-neutral")


@register.filter
def seguimiento_badge(estado):
    valor = getattr(estado, "value", estado)
    return {
        "PENDIENTE": "status-badge status-pending",
        "CONTACTADO": "status-badge status-info",
        "POSPUESTO": "status-badge status-purple",
        "TURNO_ACORDADO": "status-badge status-success",
        "NO_INTERESADO": "status-badge status-neutral",
    }.get(valor, "status-badge status-neutral")


@register.filter
def iniciales_usuario(usuario):
    """Iniciales de nombre y apellido (máximo 2); si faltan, la del username."""
    partes = (
        getattr(usuario, "first_name", ""),
        getattr(usuario, "last_name", ""),
    )
    iniciales = [
        unicodedata.normalize("NFC", parte.strip())[0].upper()[:1]
        for parte in partes
        if parte and parte.strip()
    ]
    if not iniciales:
        username = usuario.get_username() if hasattr(usuario, "get_username") else ""
        username = unicodedata.normalize("NFC", (username or "").strip())
        iniciales = [username[:1].upper()[:1]] if username else []
    return "".join(iniciales)
