from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from django.db.models import F, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from apps.core.numeros import formatear_miles
from apps.motos.models import Moto
from apps.servicios.models import Servicio

from .models import MantenimientoRealizado, TipoMantenimiento


class EstadoMantenimiento(str, Enum):
    AL_DIA = "AL_DIA"
    PROXIMO = "PROXIMO"
    VENCIDO = "VENCIDO"
    SIN_REGISTRO = "SIN_REGISTRO"
    DATOS_INSUFICIENTES = "DATOS_INSUFICIENTES"
    NO_CONFIGURADO = "NO_CONFIGURADO"


ETIQUETAS_ESTADO = {
    EstadoMantenimiento.AL_DIA: "Al día",
    EstadoMantenimiento.PROXIMO: "Próximo",
    EstadoMantenimiento.VENCIDO: "Vencido",
    EstadoMantenimiento.SIN_REGISTRO: "Sin registro",
    EstadoMantenimiento.DATOS_INSUFICIENTES: "Datos insuficientes",
    EstadoMantenimiento.NO_CONFIGURADO: "No configurado",
}


@dataclass(frozen=True, slots=True)
class ResultadoMantenimiento:
    moto: Moto
    tipo_mantenimiento: TipoMantenimiento
    ultimo_mantenimiento: MantenimientoRealizado | None
    estado: EstadoMantenimiento
    ultima_fecha: date | None = None
    ultimo_km: int | None = None
    proxima_fecha: date | None = None
    proximo_km: int | None = None
    dias_restantes: int | None = None
    km_restantes: int | None = None
    vencido_por_fecha: bool = False
    vencido_por_km: bool = False
    proximo_por_fecha: bool = False
    proximo_por_km: bool = False

    @property
    def estado_label(self):
        return ETIQUETAS_ESTADO[self.estado]

    @property
    def dias_vencido(self):
        if self.dias_restantes is None or self.dias_restantes >= 0:
            return 0
        return -self.dias_restantes

    @property
    def km_excedidos(self):
        if self.km_restantes is None or self.km_restantes >= 0:
            return 0
        return -self.km_restantes

    @property
    def avance_km(self):
        """Fracción del intervalo por kilómetros ya recorrida (puede pasar de 1)."""
        if self.km_restantes is None or self.proximo_km is None or self.ultimo_km is None:
            return None
        intervalo = self.proximo_km - self.ultimo_km
        if intervalo <= 0:
            return None
        return (intervalo - self.km_restantes) / intervalo

    @property
    def avance_fecha(self):
        """Fracción del intervalo por tiempo ya transcurrida (puede pasar de 1)."""
        if self.dias_restantes is None or self.proxima_fecha is None or self.ultima_fecha is None:
            return None
        intervalo = (self.proxima_fecha - self.ultima_fecha).days
        if intervalo <= 0:
            return None
        return (intervalo - self.dias_restantes) / intervalo

    @property
    def avance_porcentaje(self):
        """Avance del límite que llega primero, de 0 a 100, para el medidor de próximo service.

        Igual que el estado, cuenta el primer límite alcanzado: el mayor de km y fecha.
        None cuando no hay ningún intervalo calculable.
        """
        avances = [a for a in (self.avance_km, self.avance_fecha) if a is not None]
        if not avances:
            return None
        return max(0, min(100, round(max(avances) * 100)))


@dataclass(frozen=True, slots=True)
class ResumenAlertas:
    tipos_configurados: tuple[TipoMantenimiento, ...]
    alertas: tuple[ResultadoMantenimiento, ...]
    vencidos: tuple[ResultadoMantenimiento, ...]
    proximos: tuple[ResultadoMantenimiento, ...]

    @property
    def hay_reglas(self):
        return bool(self.tipos_configurados)


def sumar_meses(fecha, meses):
    if meses < 0:
        raise ValueError("La cantidad de meses no puede ser negativa.")
    indice_mes = fecha.month - 1 + meses
    anio = fecha.year + indice_mes // 12
    mes = indice_mes % 12 + 1
    dia = min(fecha.day, monthrange(anio, mes)[1])
    return fecha.replace(year=anio, month=mes, day=dia)


def calcular_estado_mantenimiento(
    moto,
    tipo_mantenimiento,
    ultimo=None,
    *,
    hoy=None,
    kilometraje_referencia=None,
):
    """Estado de un mantenimiento.

    `kilometraje_referencia` reemplaza al kilometraje registrado de la moto sin
    modificarla: sirve para calcular con el valor que el mecánico está escribiendo.
    """
    hoy = hoy or timezone.localdate()
    kilometraje = (
        kilometraje_referencia
        if kilometraje_referencia is not None
        else moto.kilometraje_actual
    )
    if not tipo_mantenimiento.activo or not tipo_mantenimiento.genera_recordatorio:
        return ResultadoMantenimiento(
            moto=moto,
            tipo_mantenimiento=tipo_mantenimiento,
            ultimo_mantenimiento=ultimo,
            estado=EstadoMantenimiento.NO_CONFIGURADO,
        )

    if ultimo is None:
        return ResultadoMantenimiento(
            moto=moto,
            tipo_mantenimiento=tipo_mantenimiento,
            ultimo_mantenimiento=None,
            estado=EstadoMantenimiento.SIN_REGISTRO,
        )

    ultima_fecha = ultimo.servicio.fecha
    ultimo_km = ultimo.servicio.kilometraje
    proxima_fecha = None
    proximo_km = None
    dias_restantes = None
    km_restantes = None
    vencido_por_fecha = False
    vencido_por_km = False
    proximo_por_fecha = False
    proximo_por_km = False
    dimension_calculable = False

    if tipo_mantenimiento.intervalo_meses is not None:
        dimension_calculable = True
        proxima_fecha = sumar_meses(
            ultima_fecha,
            tipo_mantenimiento.intervalo_meses,
        )
        dias_restantes = (proxima_fecha - hoy).days
        if hoy >= proxima_fecha:
            vencido_por_fecha = True
        elif (
            tipo_mantenimiento.aviso_dias > 0
            and hoy >= proxima_fecha - timedelta(days=tipo_mantenimiento.aviso_dias)
        ):
            proximo_por_fecha = True

    if tipo_mantenimiento.intervalo_km is not None and ultimo_km is not None:
        proximo_km = ultimo_km + tipo_mantenimiento.intervalo_km
        if kilometraje is not None:
            dimension_calculable = True
            km_restantes = proximo_km - kilometraje
            if kilometraje >= proximo_km:
                vencido_por_km = True
            elif (
                tipo_mantenimiento.aviso_km > 0
                and kilometraje >= proximo_km - tipo_mantenimiento.aviso_km
            ):
                proximo_por_km = True

    if vencido_por_fecha or vencido_por_km:
        estado = EstadoMantenimiento.VENCIDO
    elif proximo_por_fecha or proximo_por_km:
        estado = EstadoMantenimiento.PROXIMO
    elif dimension_calculable:
        estado = EstadoMantenimiento.AL_DIA
    else:
        estado = EstadoMantenimiento.DATOS_INSUFICIENTES

    return ResultadoMantenimiento(
        moto=moto,
        tipo_mantenimiento=tipo_mantenimiento,
        ultimo_mantenimiento=ultimo,
        estado=estado,
        ultima_fecha=ultima_fecha,
        ultimo_km=ultimo_km,
        proxima_fecha=proxima_fecha,
        proximo_km=proximo_km,
        dias_restantes=dias_restantes,
        km_restantes=km_restantes,
        vencido_por_fecha=vencido_por_fecha,
        vencido_por_km=vencido_por_km,
        proximo_por_fecha=proximo_por_fecha,
        proximo_por_km=proximo_por_km,
    )


def obtener_ultimos_mantenimientos(motos, tipos_mantenimiento, *, hoy=None):
    hoy = hoy or timezone.localdate()
    motos_ids = [moto.pk for moto in motos]
    tipos_ids = [tipo.pk for tipo in tipos_mantenimiento]
    if not motos_ids or not tipos_ids:
        return {}

    # La base devuelve una sola fila por (moto, tipo): la más reciente, con
    # desempate estable por servicio y por id. Antes se traía todo el historial y
    # se descartaba en Python, así que el costo crecía con los años de servicios.
    # Sólo se cargan servicio y tipo: es lo único que leen el cálculo y el
    # seguimiento (moto y cliente llegan por separado).
    realizados = (
        MantenimientoRealizado.objects.filter(
            servicio__moto_id__in=motos_ids,
            tipo_mantenimiento_id__in=tipos_ids,
            servicio__estado=Servicio.Estado.FINALIZADO,
            servicio__fecha__lte=hoy,
        )
        .annotate(
            posicion=Window(
                RowNumber(),
                partition_by=[F("servicio__moto_id"), F("tipo_mantenimiento_id")],
                order_by=[
                    F("servicio__fecha").desc(),
                    F("servicio_id").desc(),
                    F("pk").desc(),
                ],
            )
        )
        .filter(posicion=1)
        .select_related("servicio", "tipo_mantenimiento")
    )

    return {
        (realizado.servicio.moto_id, realizado.tipo_mantenimiento_id): realizado
        for realizado in realizados
    }


def construir_estados(
    motos,
    tipos_mantenimiento,
    *,
    hoy=None,
    kilometraje_referencia=None,
):
    hoy = hoy or timezone.localdate()
    motos = tuple(motos)
    tipos_mantenimiento = tuple(tipos_mantenimiento)
    ultimos = obtener_ultimos_mantenimientos(
        motos,
        tipos_mantenimiento,
        hoy=hoy,
    )
    return tuple(
        calcular_estado_mantenimiento(
            moto,
            tipo,
            ultimos.get((moto.pk, tipo.pk)),
            hoy=hoy,
            kilometraje_referencia=kilometraje_referencia,
        )
        for moto in motos
        for tipo in tipos_mantenimiento
    )


def obtener_estados_moto(moto, *, hoy=None):
    tipos = tuple(
        TipoMantenimiento.objects.filter(
            activo=True,
            genera_recordatorio=True,
        ).order_by("nombre", "pk")
    )
    return construir_estados((moto,), tipos, hoy=hoy)


def _clave_urgencia(resultado):
    prioridad_estado = 0 if resultado.estado == EstadoMantenimiento.VENCIDO else 1
    usa_fecha = resultado.vencido_por_fecha or resultado.proximo_por_fecha
    if usa_fecha:
        prioridad_dimension = 0
        urgencia = (
            resultado.proxima_fecha.toordinal()
            if resultado.proxima_fecha
            else 0
        )
    else:
        prioridad_dimension = 1
        urgencia = resultado.km_restantes if resultado.km_restantes is not None else 0
    return (
        prioridad_estado,
        prioridad_dimension,
        urgencia,
        resultado.tipo_mantenimiento.nombre.casefold(),
        resultado.moto.pk,
    )


def obtener_resumen_alertas(*, hoy=None):
    hoy = hoy or timezone.localdate()
    tipos = tuple(
        TipoMantenimiento.objects.filter(
            activo=True,
            genera_recordatorio=True,
        ).order_by("nombre", "pk")
    )
    if not tipos:
        return ResumenAlertas((), (), (), ())

    motos = tuple(
        Moto.objects.filter(
            activo=True,
            cliente__activo=True,
        )
        .select_related("cliente")
        .order_by("marca", "modelo", "pk")
    )
    estados = construir_estados(motos, tipos, hoy=hoy)
    alertas = tuple(
        sorted(
            (
                estado
                for estado in estados
                if estado.estado
                in (EstadoMantenimiento.VENCIDO, EstadoMantenimiento.PROXIMO)
            ),
            key=_clave_urgencia,
        )
    )
    vencidos = tuple(
        alerta
        for alerta in alertas
        if alerta.estado == EstadoMantenimiento.VENCIDO
    )
    proximos = tuple(
        alerta
        for alerta in alertas
        if alerta.estado == EstadoMantenimiento.PROXIMO
    )
    return ResumenAlertas(tipos, alertas, vencidos, proximos)


# --- Próximos cambios: lo que falta para cada mantenimiento al cargar un servicio ---

_SEVERIDAD_POR_ESTADO = {
    EstadoMantenimiento.VENCIDO: "vencido",
    EstadoMantenimiento.PROXIMO: "aviso",
    EstadoMantenimiento.AL_DIA: "al_dia",
    EstadoMantenimiento.DATOS_INSUFICIENTES: "sin_datos",
    EstadoMantenimiento.SIN_REGISTRO: "sin_registro",
}
_ETIQUETA_POR_SEVERIDAD = {
    "vencido": "Vencido",
    "aviso": "Dentro del aviso",
    "al_dia": "Al día",
    "sin_registro": "Sin registro previo",
    "sin_datos": "Faltan datos",
}
# Orden de las filas; sin_datos y sin_registro van al final, sin medida de avance.
_ORDEN_SEVERIDAD = {
    "vencido": 0,
    "aviso": 1,
    "al_dia": 2,
    "sin_datos": 3,
    "sin_registro": 4,
}
_MAXIMO_PENDIENTES = 4


@dataclass(frozen=True, slots=True)
class FilaProximoCambio:
    tipo_id: int
    nombre: str
    severidad: str
    etiqueta: str
    detalle: str
    corto: str
    puede_hacerse_hoy: bool


@dataclass(frozen=True, slots=True)
class ProximosCambios:
    km_referencia: int | None
    km_registrado: int | None
    km_escrito: int | None
    fecha_referencia: date
    encabezado: str
    nota: str
    filas: tuple[FilaProximoCambio, ...]
    sin_calculo: tuple[str, ...]
    hay_reglas: bool
    resumen: str

    @property
    def vencidos(self):
        return sum(1 for fila in self.filas if fila.severidad == "vencido")

    @property
    def en_aviso(self):
        return sum(1 for fila in self.filas if fila.severidad == "aviso")


def _km(valor):
    return f"{formatear_miles(valor)} km"


def _dias(valor):
    return "1 día" if valor == 1 else f"{valor} días"


def _fecha(valor):
    return f"{valor:%d/%m/%Y}"


def _limites(resultado):
    """Dimensiones calculables ("km", "fecha"), de mayor a menor avance (empata km)."""
    limites = []
    if resultado.km_restantes is not None:
        limites.append((resultado.avance_km or 0, "km"))
    if resultado.dias_restantes is not None:
        limites.append((resultado.avance_fecha or 0, "fecha"))
    return sorted(limites, key=lambda limite: -limite[0])


def _frase_km(resultado, *, primero):
    restantes, meta = resultado.km_restantes, formatear_miles(resultado.proximo_km)
    if restantes > 0:
        if primero:
            return f"faltan {_km(restantes)} (a los {meta} km)"
        return f"o a los {meta} km (faltan {_km(restantes)})"
    if restantes == 0:
        frase = f"toca ahora (a los {meta} km)"
    else:
        frase = f"se pasó por {_km(-restantes)} (tocaba a los {meta} km)"
    return frase if primero else f"y {frase}"


def _frase_fecha(resultado, *, primero):
    restantes, meta = resultado.dias_restantes, _fecha(resultado.proxima_fecha)
    if restantes > 0:
        if primero:
            return f"faltan {_dias(restantes)} ({meta})"
        return f"o el {meta} (faltan {_dias(restantes)})"
    if restantes == 0:
        frase = f"vence hoy ({meta})"
    else:
        frase = f"venció hace {_dias(-restantes)} (el {meta})"
    return frase if primero else f"y {frase}"


def _corto_limite(resultado, dimension):
    if dimension == "km":
        restantes = resultado.km_restantes
        if restantes < 0:
            return f"se pasó por {_km(-restantes)}"
        return "toca ahora" if restantes == 0 else f"en {_km(restantes)}"
    restantes = resultado.dias_restantes
    if restantes < 0:
        return f"venció hace {_dias(-restantes)}"
    return "vence hoy" if restantes == 0 else f"en {_dias(restantes)}"


def _construir_fila(resultado):
    severidad = _SEVERIDAD_POR_ESTADO[resultado.estado]
    if severidad == "sin_registro":
        detalle, corto = "Sin registro previo", "sin registro previo"
    elif severidad == "sin_datos":
        corto = "faltan datos"
        if resultado.ultimo_km is None:
            detalle = "Falta el kilometraje del último cambio"
        else:
            detalle = (
                "Ingresá el kilometraje para calcularlo "
                f"(tocaba a los {_km(resultado.proximo_km)})"
            )
    else:
        # Si algún límite ya venció, el que todavía falta no se muestra.
        vencido = {"km": resultado.vencido_por_km, "fecha": resultado.vencido_por_fecha}
        limites = _limites(resultado)
        limites = [limite for limite in limites if vencido[limite[1]]] or limites
        frases = {"km": _frase_km, "fecha": _frase_fecha}
        detalle = " · ".join(
            frases[dimension](resultado, primero=indice == 0)
            for indice, (_, dimension) in enumerate(limites)
        )
        corto = _corto_limite(resultado, limites[0][1])
    tipo = resultado.tipo_mantenimiento
    return FilaProximoCambio(
        tipo_id=tipo.pk,
        nombre=tipo.nombre,
        severidad=severidad,
        etiqueta=_ETIQUETA_POR_SEVERIDAD[severidad],
        detalle=detalle,
        corto=corto,
        puede_hacerse_hoy=severidad in ("vencido", "aviso"),
    )


def _clave_fila(par):
    resultado, fila = par
    orden = _ORDEN_SEVERIDAD[fila.severidad]
    avance = 0
    if orden <= _ORDEN_SEVERIDAD["al_dia"]:
        avance = max(limite[0] for limite in _limites(resultado))
    return (orden, -avance, fila.nombre.casefold())


def _encabezado(km_registrado, km_escrito):
    if km_escrito is not None and km_registrado is not None and km_escrito > km_registrado:
        return (
            f"Según {_km(km_escrito)} (+{formatear_miles(km_escrito - km_registrado)} "
            "desde el último registro)"
        )
    if km_escrito is not None and km_escrito > 0 and km_registrado is None:
        return f"Según {_km(km_escrito)}"
    if km_registrado is not None:
        return f"Según el último kilometraje registrado ({_km(km_registrado)})"
    return (
        "La moto no tiene kilometraje registrado: "
        "ingresalo para calcular lo que falta por km."
    )


def _resumen(filas):
    vencidos = sum(1 for fila in filas if fila.severidad == "vencido")
    avisos = sum(1 for fila in filas if fila.severidad == "aviso")
    partes = []
    if vencidos:
        partes.append(f"{vencidos} vencido{'s' if vencidos > 1 else ''}")
    if avisos:
        partes.append(f"{avisos} dentro del aviso")
    if partes:
        return ", ".join(partes)
    if any(fila.severidad == "al_dia" for fila in filas):
        return "Todo al día"
    return ""


def obtener_proximos_cambios(moto, *, kilometraje=None, fecha=None, hoy=None):
    """Cuánto falta para cada mantenimiento de la moto, sin guardar nada.

    `kilometraje` es lo que el mecánico escribió (se usa el mayor entre eso y el
    registrado) y `fecha` la fecha para las distancias en días. El último cambio de
    cada tipo se busca siempre con la fecha real `hoy`. Hace 2 consultas como máximo.
    """
    hoy = hoy or timezone.localdate()
    fecha = fecha or hoy
    activos = tuple(TipoMantenimiento.objects.filter(activo=True).order_by("nombre", "pk"))
    reglas = tuple(tipo for tipo in activos if tipo.genera_recordatorio)
    sin_calculo = tuple(tipo.nombre for tipo in activos if not tipo.genera_recordatorio)

    km_registrado = moto.kilometraje_actual
    km_referencia = max(
        (km for km in (km_registrado, kilometraje) if km is not None), default=None
    )
    ultimos = obtener_ultimos_mantenimientos((moto,), reglas, hoy=hoy)
    pares = []
    for tipo in reglas:
        resultado = calcular_estado_mantenimiento(
            moto,
            tipo,
            ultimos.get((moto.pk, tipo.pk)),
            hoy=fecha,
            kilometraje_referencia=km_referencia,
        )
        if resultado.estado != EstadoMantenimiento.NO_CONFIGURADO:
            pares.append((resultado, _construir_fila(resultado)))
    filas = tuple(fila for _, fila in sorted(pares, key=_clave_fila))

    notas = []
    if kilometraje is not None and km_registrado is not None and kilometraje < km_registrado:
        notas.append("El kilometraje escrito es menor al registrado: se usa el registrado.")
    if fecha != hoy:
        notas.append(f"Días calculados al {_fecha(fecha)}.")

    return ProximosCambios(
        km_referencia=km_referencia,
        km_registrado=km_registrado,
        km_escrito=kilometraje,
        fecha_referencia=fecha,
        encabezado=_encabezado(km_registrado, kilometraje),
        nota=" ".join(notas),
        filas=filas,
        sin_calculo=sin_calculo,
        hay_reglas=bool(reglas),
        resumen=_resumen(filas),
    )


def resumen_pendientes(proximos, *, excluir_tipos=()):
    """Frase para el mensaje de éxito: qué queda pendiente (o lo próximo si no hay nada).

    `excluir_tipos` son ids de tipos que se acaban de hacer: no cuentan como pendientes.
    """
    pendientes = [
        fila
        for fila in proximos.filas
        if fila.severidad in ("vencido", "aviso") and fila.tipo_id not in excluir_tipos
    ]
    if pendientes:
        partes = [
            f"{fila.nombre} ({fila.corto})"
            if fila.severidad == "vencido"
            else f"{fila.nombre} {fila.corto}"
            for fila in pendientes[:_MAXIMO_PENDIENTES]
        ]
        texto = " · ".join(partes)
        resto = len(pendientes) - _MAXIMO_PENDIENTES
        if resto > 0:
            texto += f" y {resto} más"
        return f"Quedó pendiente: {texto}."
    for fila in proximos.filas:
        if fila.severidad == "al_dia":
            return f"Todo al día; lo próximo: {fila.nombre} {fila.corto}."
    return ""
