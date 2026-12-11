import random
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.mantenimientos.services import obtener_ultimos_mantenimientos
from apps.motos.models import Moto
from apps.servicios.models import Servicio


def ultimos_segun_la_implementacion_anterior(motos, tipos, *, hoy):
    """Copia de la versión que trae todo el historial y se queda con el primero."""
    realizados = (
        MantenimientoRealizado.objects.filter(
            servicio__moto_id__in=[moto.pk for moto in motos],
            tipo_mantenimiento_id__in=[tipo.pk for tipo in tipos],
            servicio__estado=Servicio.Estado.FINALIZADO,
            servicio__fecha__lte=hoy,
        )
        .select_related("servicio", "tipo_mantenimiento")
        .order_by(
            "servicio__moto_id",
            "tipo_mantenimiento_id",
            "-servicio__fecha",
            "-servicio_id",
            "-pk",
        )
    )
    ultimos = {}
    for realizado in realizados:
        clave = (realizado.servicio.moto_id, realizado.tipo_mantenimiento_id)
        ultimos.setdefault(clave, realizado)
    return ultimos


class UltimosMantenimientosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hoy = timezone.localdate()
        cliente = Cliente.objects.create(nombre="Carlos", apellido="González")
        cls.motos = [
            Moto.objects.create(
                cliente=cliente, marca="Honda", modelo=f"Modelo {i}", patente=f"AA{i}00BB"
            )
            for i in range(6)
        ]
        cls.tipos = [
            TipoMantenimiento.objects.create(nombre=f"Trabajo {i}") for i in range(4)
        ]
        cls.cliente = cliente

    def crear_servicio(self, moto, *, dias, estado=Servicio.Estado.FINALIZADO, tipos=()):
        servicio = Servicio.objects.bulk_create(
            [
                Servicio(
                    moto=moto,
                    cliente=self.cliente,
                    fecha=self.hoy + timedelta(days=dias),
                    estado=estado,
                )
            ]
        )[0]
        return [
            MantenimientoRealizado.objects.create(
                servicio=servicio, tipo_mantenimiento=tipo
            )
            for tipo in tipos
        ]

    def claves(self, resultado):
        return {clave: realizado.pk for clave, realizado in resultado.items()}

    def test_elige_el_servicio_mas_reciente_y_desempata_por_id_mayor(self):
        moto, tipo = self.motos[0], self.tipos[0]
        self.crear_servicio(moto, dias=-30, tipos=[tipo])
        # Dos servicios el mismo día: gana el creado después (mayor id).
        self.crear_servicio(moto, dias=-10, tipos=[tipo])
        ultimo = self.crear_servicio(moto, dias=-10, tipos=[tipo])[0]

        resultado = obtener_ultimos_mantenimientos([moto], [tipo], hoy=self.hoy)

        self.assertEqual(resultado[(moto.pk, tipo.pk)].pk, ultimo.pk)

    def test_ignora_servicios_futuros_abiertos_y_cancelados(self):
        moto, tipo = self.motos[0], self.tipos[0]
        valido = self.crear_servicio(moto, dias=-40, tipos=[tipo])[0]
        self.crear_servicio(moto, dias=5, tipos=[tipo])
        self.crear_servicio(
            moto, dias=-1, estado=Servicio.Estado.ABIERTO, tipos=[tipo]
        )
        self.crear_servicio(
            moto, dias=-2, estado=Servicio.Estado.CANCELADO, tipos=[tipo]
        )

        resultado = obtener_ultimos_mantenimientos([moto], [tipo], hoy=self.hoy)

        self.assertEqual(resultado[(moto.pk, tipo.pk)].pk, valido.pk)

    def test_un_servicio_de_hoy_cuenta(self):
        moto, tipo = self.motos[0], self.tipos[0]
        de_hoy = self.crear_servicio(moto, dias=0, tipos=[tipo])[0]

        resultado = obtener_ultimos_mantenimientos([moto], [tipo], hoy=self.hoy)

        self.assertEqual(resultado[(moto.pk, tipo.pk)].pk, de_hoy.pk)

    def test_sin_motos_o_sin_tipos_devuelve_vacio(self):
        self.assertEqual(obtener_ultimos_mantenimientos([], self.tipos, hoy=self.hoy), {})
        self.assertEqual(obtener_ultimos_mantenimientos(self.motos, [], hoy=self.hoy), {})

    def test_coincide_con_la_implementacion_anterior_con_datos_mezclados(self):
        azar = random.Random(20261209)
        estados = list(Servicio.Estado.values)
        for moto in self.motos:
            for _ in range(14):
                self.crear_servicio(
                    moto,
                    dias=azar.randint(-45, 10),
                    estado=azar.choice(estados),
                    tipos=azar.sample(self.tipos, azar.randint(0, len(self.tipos))),
                )

        nueva = obtener_ultimos_mantenimientos(self.motos, self.tipos, hoy=self.hoy)
        anterior = ultimos_segun_la_implementacion_anterior(
            self.motos, self.tipos, hoy=self.hoy
        )

        self.assertGreater(len(anterior), 10)
        self.assertEqual(self.claves(nueva), self.claves(anterior))

    def test_una_sola_consulta_y_sin_consultas_extra_al_leer_lo_que_usa_el_calculo(self):
        for moto in self.motos[:3]:
            for dias in (-60, -30, -5):
                self.crear_servicio(moto, dias=dias, tipos=self.tipos[:3])

        with self.assertNumQueries(1):
            resultado = obtener_ultimos_mantenimientos(
                self.motos, self.tipos, hoy=self.hoy
            )
            for realizado in resultado.values():
                # Lo único que leen calcular_estado_mantenimiento y el seguimiento.
                realizado.pk
                realizado.servicio.fecha
                realizado.servicio.kilometraje
                realizado.servicio.moto_id
                realizado.tipo_mantenimiento.nombre

        self.assertEqual(len(resultado), 9)
