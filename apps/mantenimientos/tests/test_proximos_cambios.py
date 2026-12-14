from datetime import date

from django.test import TestCase
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.mantenimientos.services import (
    calcular_estado_mantenimiento,
    construir_estados,
    obtener_proximos_cambios,
    resumen_pendientes,
)
from apps.motos.models import Moto
from apps.servicios.models import Servicio

# Fecha fija: todos los tests pasan `hoy=` para no depender del día en que corren.
HOY = date(2026, 12, 11)


class ProximosCambiosBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # El catálogo de la migración tiene nombres como "Cambio de aceite": se
        # vacía para armar las reglas de cada test sin chocar con el nombre único.
        TipoMantenimiento.objects.all().delete()
        cliente = Cliente.objects.create(nombre="Carlos", apellido="González")
        cls.moto = Moto.objects.create(
            cliente=cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=12000,
        )

    def tipo(self, nombre, **cambios):
        valores = {
            "activo": True,
            "genera_recordatorio": True,
            "intervalo_meses": None,
            "intervalo_km": None,
            "aviso_dias": 30,
            "aviso_km": 0,
        }
        valores.update(cambios)
        return TipoMantenimiento.objects.create(nombre=nombre, **valores)

    def registrar(self, tipo, fecha, kilometraje, *, estado=Servicio.Estado.FINALIZADO):
        servicio = Servicio.objects.create(
            moto=self.moto, fecha=fecha, kilometraje=kilometraje, estado=estado
        )
        return MantenimientoRealizado.objects.create(
            servicio=servicio, tipo_mantenimiento=tipo
        )

    def proximos(self, **parametros):
        parametros.setdefault("hoy", HOY)
        return obtener_proximos_cambios(self.moto, **parametros)

    def fila(self, proximos, tipo):
        (fila,) = [f for f in proximos.filas if f.tipo_id == tipo.pk]
        return fila


class FilasPorKilometrajeTests(ProximosCambiosBase):
    def setUp(self):
        self.aceite = self.tipo("Cambio de aceite", intervalo_km=3000, aviso_km=500)
        self.registrar(self.aceite, date(2026, 6, 1), 12000)

    def test_ejemplo_del_pedido_dentro_del_aviso(self):
        proximos = self.proximos(kilometraje=14500)
        fila = self.fila(proximos, self.aceite)

        self.assertEqual(fila.nombre, "Cambio de aceite")
        self.assertEqual(fila.severidad, "aviso")
        self.assertEqual(fila.etiqueta, "Dentro del aviso")
        self.assertEqual(fila.detalle, "faltan 500 km (a los 15.000 km)")
        self.assertEqual(fila.corto, "en 500 km")
        self.assertTrue(fila.puede_hacerse_hoy)
        self.assertEqual(
            proximos.encabezado,
            "Según 14.500 km (+2.500 desde el último registro)",
        )
        self.assertEqual(proximos.km_registrado, 12000)
        self.assertEqual(proximos.km_escrito, 14500)
        self.assertEqual(proximos.km_referencia, 14500)
        self.assertEqual(proximos.fecha_referencia, HOY)
        self.assertEqual(proximos.nota, "")
        self.assertTrue(proximos.hay_reglas)
        self.assertEqual(proximos.resumen, "1 dentro del aviso")

    def test_borde_del_aviso_por_kilometros(self):
        self.aceite.aviso_km = 499
        self.aceite.save()

        fila = self.fila(self.proximos(kilometraje=14500), self.aceite)

        self.assertEqual(fila.severidad, "al_dia")
        self.assertEqual(fila.etiqueta, "Al día")
        self.assertFalse(fila.puede_hacerse_hoy)

    def test_vencido_por_kilometros(self):
        # Último cambio a 11.200 km: tocaba a los 14.200 km.
        MantenimientoRealizado.objects.all().delete()
        self.registrar(self.aceite, date(2026, 7, 1), 11200)

        proximos = self.proximos(kilometraje=14500)
        fila = self.fila(proximos, self.aceite)

        self.assertEqual(fila.severidad, "vencido")
        self.assertEqual(fila.etiqueta, "Vencido")
        self.assertEqual(
            fila.detalle, "se pasó por 300 km (tocaba a los 14.200 km)"
        )
        self.assertEqual(fila.corto, "se pasó por 300 km")
        self.assertTrue(fila.puede_hacerse_hoy)
        self.assertEqual(proximos.resumen, "1 vencido")
        self.assertEqual(proximos.vencidos, 1)
        self.assertEqual(proximos.en_aviso, 0)

    def test_toca_ahora_cuando_el_kilometraje_es_justo_el_limite(self):
        fila = self.fila(self.proximos(kilometraje=15000), self.aceite)

        self.assertEqual(fila.severidad, "vencido")
        self.assertEqual(fila.detalle, "toca ahora (a los 15.000 km)")
        self.assertEqual(fila.corto, "toca ahora")

    def test_al_dia_fuera_del_aviso_muestra_la_distancia(self):
        proximos = self.proximos(kilometraje=13000)
        fila = self.fila(proximos, self.aceite)

        self.assertEqual(fila.severidad, "al_dia")
        self.assertEqual(fila.detalle, "faltan 2.000 km (a los 15.000 km)")
        self.assertEqual(fila.corto, "en 2.000 km")
        self.assertFalse(fila.puede_hacerse_hoy)
        self.assertEqual(proximos.resumen, "Todo al día")

    def test_singular_de_un_kilometro(self):
        fila = self.fila(self.proximos(kilometraje=14999), self.aceite)

        self.assertEqual(fila.detalle, "faltan 1 km (a los 15.000 km)")
        self.assertEqual(fila.corto, "en 1 km")

    def test_ignora_servicios_no_finalizados(self):
        # Un servicio abierto posterior no reemplaza al último cambio finalizado.
        self.registrar(
            self.aceite, date(2026, 8, 1), 13000, estado=Servicio.Estado.ABIERTO
        )

        fila = self.fila(self.proximos(kilometraje=14500), self.aceite)

        self.assertEqual(fila.detalle, "faltan 500 km (a los 15.000 km)")


class FilasPorTiempoTests(ProximosCambiosBase):
    def test_dentro_del_aviso_por_dias(self):
        tipo = self.tipo("Líquido de frenos", intervalo_meses=6, aviso_dias=30)
        self.registrar(tipo, date(2026, 6, 20), None)

        fila = self.fila(self.proximos(), tipo)

        self.assertEqual(fila.severidad, "aviso")
        self.assertEqual(fila.detalle, "faltan 9 días (20/12/2026)")
        self.assertEqual(fila.corto, "en 9 días")
        self.assertTrue(fila.puede_hacerse_hoy)

    def test_singular_de_un_dia(self):
        tipo = self.tipo("Líquido de frenos", intervalo_meses=6, aviso_dias=30)
        self.registrar(tipo, date(2026, 6, 20), None)

        fila = self.fila(self.proximos(hoy=date(2026, 12, 19)), tipo)

        self.assertEqual(fila.detalle, "faltan 1 día (20/12/2026)")
        self.assertEqual(fila.corto, "en 1 día")

    def test_solo_por_tiempo_al_dia(self):
        tipo = self.tipo("Líquido de frenos", intervalo_meses=6, aviso_dias=30)
        self.registrar(tipo, date(2026, 10, 10), None)

        fila = self.fila(self.proximos(), tipo)

        self.assertEqual(fila.severidad, "al_dia")
        self.assertEqual(fila.detalle, "faltan 120 días (10/04/2027)")
        self.assertEqual(fila.corto, "en 120 días")
        self.assertFalse(fila.puede_hacerse_hoy)

    def test_vencido_por_tiempo(self):
        tipo = self.tipo("Líquido de frenos", intervalo_meses=12)
        self.registrar(tipo, date(2025, 12, 1), None)

        fila = self.fila(self.proximos(hoy=date(2026, 12, 16)), tipo)

        self.assertEqual(fila.severidad, "vencido")
        self.assertEqual(fila.detalle, "venció hace 15 días (el 01/12/2026)")
        self.assertEqual(fila.corto, "venció hace 15 días")

    def test_vence_hoy_y_singular_de_hace_un_dia(self):
        tipo = self.tipo("Líquido de frenos", intervalo_meses=12)
        self.registrar(tipo, date(2026, 9, 23), None)

        hoy = self.fila(self.proximos(hoy=date(2027, 9, 23)), tipo)
        ayer = self.fila(self.proximos(hoy=date(2027, 9, 24)), tipo)

        self.assertEqual(hoy.severidad, "vencido")
        self.assertEqual(hoy.detalle, "vence hoy (23/09/2027)")
        self.assertEqual(hoy.corto, "vence hoy")
        self.assertEqual(ayer.detalle, "venció hace 1 día (el 23/09/2027)")


class KilometrosYMesesJuntosTests(ProximosCambiosBase):
    def setUp(self):
        self.tipo_mixto = self.tipo(
            "Cambio de aceite",
            intervalo_km=3000,
            intervalo_meses=12,
            aviso_km=500,
            aviso_dias=30,
        )

    def test_el_limite_con_mas_avance_va_primero_y_el_otro_con_o(self):
        self.registrar(self.tipo_mixto, date(2026, 9, 23), 12000)

        fila = self.fila(self.proximos(kilometraje=14500), self.tipo_mixto)

        self.assertEqual(
            fila.detalle,
            "faltan 500 km (a los 15.000 km) · o el 23/09/2027 (faltan 286 días)",
        )
        self.assertEqual(fila.corto, "en 500 km")
        self.assertEqual(fila.severidad, "aviso")

    def test_si_el_tiempo_avanzo_mas_va_primero_el_tiempo(self):
        self.registrar(self.tipo_mixto, date(2026, 1, 15), 12000)

        fila = self.fila(self.proximos(kilometraje=13000), self.tipo_mixto)

        self.assertEqual(fila.severidad, "al_dia")
        self.assertEqual(
            fila.detalle,
            "faltan 35 días (15/01/2027) · o a los 15.000 km (faltan 2.000 km)",
        )
        self.assertEqual(fila.corto, "en 35 días")

    def test_ambos_vencidos_con_km_primero(self):
        self.registrar(self.tipo_mixto, date(2025, 12, 1), 11200)

        fila = self.fila(
            self.proximos(kilometraje=14500, hoy=date(2026, 12, 16)),
            self.tipo_mixto,
        )

        self.assertEqual(fila.severidad, "vencido")
        self.assertEqual(
            fila.detalle,
            "se pasó por 300 km (tocaba a los 14.200 km)"
            " · y venció hace 15 días (el 01/12/2026)",
        )
        self.assertEqual(fila.corto, "se pasó por 300 km")

    def test_ambos_vencidos_con_tiempo_primero(self):
        tipo = self.tipo(
            "Correa", intervalo_km=3000, intervalo_meses=3, aviso_km=0, aviso_dias=0
        )
        self.registrar(tipo, date(2026, 6, 1), 11200)

        fila = self.fila(
            self.proximos(kilometraje=14500, hoy=date(2026, 12, 16)), tipo
        )

        self.assertEqual(
            fila.detalle,
            "venció hace 106 días (el 01/09/2026)"
            " · y se pasó por 300 km (tocaba a los 14.200 km)",
        )
        self.assertEqual(fila.corto, "venció hace 106 días")

    def test_segundo_limite_en_cero_cuando_el_otro_ya_se_paso(self):
        self.registrar(self.tipo_mixto, date(2025, 12, 1), 11200)
        fila = self.fila(
            self.proximos(kilometraje=14200, hoy=date(2026, 12, 16)),
            self.tipo_mixto,
        )
        self.assertEqual(
            fila.detalle,
            "venció hace 15 días (el 01/12/2026) · y toca ahora (a los 14.200 km)",
        )

        tipo = self.tipo(
            "Frenos", intervalo_km=3000, intervalo_meses=12, aviso_km=0, aviso_dias=0
        )
        self.registrar(tipo, date(2025, 12, 16), 11200)
        fila = self.fila(
            self.proximos(kilometraje=14500, hoy=date(2026, 12, 16)), tipo
        )
        self.assertEqual(
            fila.detalle,
            "se pasó por 300 km (tocaba a los 14.200 km) · y vence hoy (16/12/2026)",
        )

    def test_vencido_por_km_no_muestra_la_fecha_que_falta(self):
        self.registrar(self.tipo_mixto, date(2026, 9, 23), 12000)

        fila = self.fila(self.proximos(kilometraje=15200), self.tipo_mixto)

        self.assertEqual(fila.detalle, "se pasó por 200 km (tocaba a los 15.000 km)")
        self.assertEqual(fila.corto, "se pasó por 200 km")

    def test_vencido_por_fecha_no_muestra_el_km_que_falta(self):
        self.registrar(self.tipo_mixto, date(2025, 12, 1), 12000)

        fila = self.fila(
            self.proximos(kilometraje=13000, hoy=date(2026, 12, 16)),
            self.tipo_mixto,
        )

        self.assertEqual(fila.detalle, "venció hace 15 días (el 01/12/2026)")
        self.assertEqual(fila.corto, "venció hace 15 días")

    def test_limite_en_cero_no_muestra_el_que_falta(self):
        self.registrar(self.tipo_mixto, date(2026, 12, 11), 11000)
        # Km: faltan 0 (toca ahora); tiempo: faltan 365 días.
        fila = self.fila(self.proximos(kilometraje=14000), self.tipo_mixto)
        self.assertEqual(fila.detalle, "toca ahora (a los 14.000 km)")

        tipo_dias = self.tipo(
            "Frenos", intervalo_km=100000, intervalo_meses=12, aviso_dias=0
        )
        self.registrar(tipo_dias, date(2026, 12, 11), 11000)
        fila = self.fila(self.proximos(hoy=date(2027, 12, 11)), tipo_dias)
        self.assertEqual(fila.detalle, "vence hoy (11/12/2027)")


class FilasSinCalculoCompletoTests(ProximosCambiosBase):
    def test_sin_registro_previo(self):
        tipo = self.tipo("Cambio de aceite", intervalo_km=3000)

        proximos = self.proximos(kilometraje=14500)
        fila = self.fila(proximos, tipo)

        self.assertEqual(fila.severidad, "sin_registro")
        self.assertEqual(fila.etiqueta, "Sin registro previo")
        self.assertEqual(fila.detalle, "Sin registro previo")
        self.assertEqual(fila.corto, "sin registro previo")
        self.assertFalse(fila.puede_hacerse_hoy)
        self.assertEqual(proximos.resumen, "")

    def test_regla_solo_por_km_con_ultimo_registro_sin_km(self):
        tipo = self.tipo("Cambio de aceite", intervalo_km=3000)
        self.registrar(tipo, date(2026, 6, 1), None)

        fila = self.fila(self.proximos(kilometraje=14500), tipo)

        self.assertEqual(fila.severidad, "sin_datos")
        self.assertEqual(fila.etiqueta, "Faltan datos")
        self.assertEqual(fila.detalle, "Falta el kilometraje del último cambio")
        self.assertEqual(fila.corto, "faltan datos")
        self.assertFalse(fila.puede_hacerse_hoy)

    def test_sin_ningun_kilometraje_pide_ingresarlo(self):
        tipo = self.tipo("Cambio de aceite", intervalo_km=3000)
        self.registrar(tipo, date(2026, 6, 1), 12000)
        self.moto.kilometraje_actual = None

        proximos = self.proximos()
        fila = self.fila(proximos, tipo)

        self.assertIsNone(proximos.km_referencia)
        self.assertIsNone(proximos.km_registrado)
        self.assertIsNone(proximos.km_escrito)
        self.assertEqual(
            proximos.encabezado,
            "La moto no tiene kilometraje registrado: "
            "ingresalo para calcular lo que falta por km.",
        )
        self.assertEqual(fila.severidad, "sin_datos")
        self.assertEqual(
            fila.detalle,
            "Ingresá el kilometraje para calcularlo (tocaba a los 15.000 km)",
        )

    def test_moto_sin_registrado_con_kilometraje_escrito(self):
        tipo = self.tipo("Cambio de aceite", intervalo_km=3000)
        self.registrar(tipo, date(2026, 6, 1), 12000)
        self.moto.kilometraje_actual = None

        proximos = self.proximos(kilometraje=14500)

        self.assertEqual(proximos.encabezado, "Según 14.500 km")
        self.assertEqual(proximos.km_referencia, 14500)
        self.assertEqual(
            self.fila(proximos, tipo).detalle, "faltan 500 km (a los 15.000 km)"
        )


class KilometrajeEscritoTests(ProximosCambiosBase):
    def setUp(self):
        self.aceite = self.tipo("Cambio de aceite", intervalo_km=3000, aviso_km=500)
        self.registrar(self.aceite, date(2026, 6, 1), 12000)

    def test_menor_al_registrado_usa_el_registrado_y_avisa(self):
        proximos = self.proximos(kilometraje=11000)

        self.assertEqual(proximos.km_referencia, 12000)
        self.assertEqual(proximos.km_escrito, 11000)
        self.assertEqual(
            proximos.nota,
            "El kilometraje escrito es menor al registrado: se usa el registrado.",
        )
        self.assertEqual(
            proximos.encabezado,
            "Según el último kilometraje registrado (12.000 km)",
        )
        self.assertEqual(
            self.fila(proximos, self.aceite).detalle,
            "faltan 3.000 km (a los 15.000 km)",
        )

    def test_igual_o_sin_escribir_usa_el_registrado_sin_nota(self):
        for kilometraje in (12000, None):
            with self.subTest(kilometraje=kilometraje):
                proximos = self.proximos(kilometraje=kilometraje)

                self.assertEqual(proximos.km_referencia, 12000)
                self.assertEqual(proximos.nota, "")
                self.assertEqual(
                    proximos.encabezado,
                    "Según el último kilometraje registrado (12.000 km)",
                )


class FechaDeReferenciaTests(ProximosCambiosBase):
    def test_dias_desde_la_fecha_pero_el_ultimo_registro_con_la_fecha_real(self):
        tipo = self.tipo("Cambio de aceite", intervalo_meses=12)
        self.registrar(tipo, date(2026, 1, 10), None)
        # Posterior a `fecha` y anterior a `hoy`: cuenta como último cambio.
        self.registrar(tipo, date(2026, 8, 1), None)
        # Posterior a `hoy`: todavía no pasó, no cuenta.
        self.registrar(tipo, date(2027, 1, 1), None)

        proximos = self.proximos(fecha=date(2026, 6, 1))
        fila = self.fila(proximos, tipo)

        self.assertEqual(proximos.fecha_referencia, date(2026, 6, 1))
        self.assertEqual(proximos.nota, "Días calculados al 01/06/2026.")
        self.assertEqual(fila.detalle, "faltan 426 días (01/08/2027)")

    def test_la_nota_junta_ambos_avisos(self):
        tipo = self.tipo("Cambio de aceite", intervalo_km=3000)
        self.registrar(tipo, date(2026, 6, 1), 12000)

        proximos = self.proximos(kilometraje=11000, fecha=date(2026, 6, 1))

        self.assertEqual(
            proximos.nota,
            "El kilometraje escrito es menor al registrado: se usa el registrado."
            " Días calculados al 01/06/2026.",
        )

    def test_sin_parametros_usa_la_fecha_de_hoy(self):
        proximos = obtener_proximos_cambios(self.moto)

        self.assertEqual(proximos.fecha_referencia, timezone.localdate())
        self.assertEqual(proximos.nota, "")


class TiposExcluidosTests(ProximosCambiosBase):
    def test_inactivos_y_sin_alertas_no_generan_filas(self):
        regla = self.tipo("Aceite", intervalo_km=3000)
        self.registrar(regla, date(2026, 6, 1), 12000)
        self.tipo("Zeta sin alertas", genera_recordatorio=False, intervalo_km=5000)
        self.tipo("Beta sin alertas", genera_recordatorio=False)
        self.tipo("Inactivo", activo=False, intervalo_km=3000)

        proximos = self.proximos()

        self.assertEqual([f.nombre for f in proximos.filas], ["Aceite"])
        self.assertEqual(
            proximos.sin_calculo, ("Beta sin alertas", "Zeta sin alertas")
        )
        self.assertTrue(proximos.hay_reglas)

    def test_sin_reglas_hay_reglas_es_falso(self):
        self.tipo("Alfa sin alertas", genera_recordatorio=False)

        proximos = self.proximos(kilometraje=14500)

        self.assertFalse(proximos.hay_reglas)
        self.assertEqual(proximos.filas, ())
        self.assertEqual(proximos.sin_calculo, ("Alfa sin alertas",))
        self.assertEqual(proximos.resumen, "")
        self.assertEqual(resumen_pendientes(proximos), "")

class CatalogoInicialTests(TestCase):
    def test_instalacion_nueva_sin_reglas(self):
        # Instalación nueva: el catálogo existe pero ninguna regla genera alertas.
        moto = Moto.objects.create(
            cliente=Cliente.objects.create(nombre="Ana", apellido="Pérez"),
            patente="AA111BB",
            marca="Honda",
            modelo="Wave",
        )
        activos = list(
            TipoMantenimiento.objects.filter(activo=True).values_list(
                "nombre", flat=True
            )
        )

        with self.assertNumQueries(1):
            proximos = obtener_proximos_cambios(moto, hoy=HOY)

        self.assertFalse(proximos.hay_reglas)
        self.assertEqual(proximos.filas, ())
        self.assertEqual(proximos.resumen, "")
        self.assertEqual(resumen_pendientes(proximos), "")
        self.assertEqual(len(proximos.sin_calculo), len(activos))
        self.assertEqual(set(proximos.sin_calculo), set(activos))


class OrdenDeFilasTests(ProximosCambiosBase):
    def test_vencidos_aviso_al_dia_sin_datos_y_sin_registro(self):
        km = {"intervalo_km": 1000}
        # Referencia 14.500 km: restan 1000 - (14500 - ultimo_km).
        vencido_leve = self.tipo("Aceite", **km)  # tocaba a los 14.200: avance 1,3
        vencido_grave = self.tipo("Bujía", **km)  # tocaba a los 13.000: avance 2,5
        aviso = self.tipo("Cadena", intervalo_km=1000, aviso_km=1000)
        al_dia_alto = self.tipo("Filtro", **km)
        al_dia_bajo = self.tipo("Bateria", **km)
        sin_datos = self.tipo("Zapatas", **km)
        self.tipo("Correa", **km)
        self.tipo("bomba", **km)
        self.tipo("Amortiguador", **km)
        self.registrar(vencido_leve, date(2026, 6, 1), 13200)
        self.registrar(vencido_grave, date(2026, 6, 1), 12000)
        self.registrar(aviso, date(2026, 6, 1), 14000)
        self.registrar(al_dia_alto, date(2026, 6, 1), 14400)
        self.registrar(al_dia_bajo, date(2026, 6, 1), 14500)
        self.registrar(sin_datos, date(2026, 6, 1), None)

        proximos = self.proximos(kilometraje=14500)

        self.assertEqual(
            [(f.nombre, f.severidad) for f in proximos.filas],
            [
                ("Bujía", "vencido"),
                ("Aceite", "vencido"),
                ("Cadena", "aviso"),
                ("Filtro", "al_dia"),
                ("Bateria", "al_dia"),
                ("Zapatas", "sin_datos"),
                ("Amortiguador", "sin_registro"),
                ("bomba", "sin_registro"),
                ("Correa", "sin_registro"),
            ],
        )
        self.assertEqual(proximos.vencidos, 2)
        self.assertEqual(proximos.en_aviso, 1)
        self.assertEqual(proximos.resumen, "2 vencidos, 1 dentro del aviso")

    def test_empate_de_avance_se_desempata_por_nombre(self):
        beta = self.tipo("Beta", intervalo_km=3000)
        alfa = self.tipo("alfa", intervalo_km=3000)
        self.registrar(beta, date(2026, 6, 1), 12000)
        self.registrar(alfa, date(2026, 6, 1), 12000)

        proximos = self.proximos()

        self.assertEqual([f.nombre for f in proximos.filas], ["alfa", "Beta"])


class KilometrajeReferenciaTests(ProximosCambiosBase):
    def setUp(self):
        self.aceite = self.tipo("Cambio de aceite", intervalo_km=3000, aviso_km=500)
        self.ultimo = self.registrar(self.aceite, date(2026, 6, 1), 12000)

    def test_usa_la_referencia_sin_tocar_la_moto_ni_la_base(self):
        instantanea = Moto.objects.values_list(
            "kilometraje_actual", "actualizado_en"
        ).get(pk=self.moto.pk)

        resultado = calcular_estado_mantenimiento(
            self.moto,
            self.aceite,
            self.ultimo,
            hoy=HOY,
            kilometraje_referencia=14500,
        )
        (estado,) = construir_estados(
            [self.moto], [self.aceite], hoy=HOY, kilometraje_referencia=14500
        )
        obtener_proximos_cambios(self.moto, kilometraje=14500, hoy=HOY)

        self.assertEqual(resultado.km_restantes, 500)
        self.assertEqual(estado.km_restantes, 500)
        self.assertEqual(self.moto.kilometraje_actual, 12000)
        self.assertEqual(
            Moto.objects.values_list("kilometraje_actual", "actualizado_en").get(
                pk=self.moto.pk
            ),
            instantanea,
        )

    def test_cero_es_una_referencia_valida(self):
        resultado = calcular_estado_mantenimiento(
            self.moto,
            self.aceite,
            self.ultimo,
            hoy=HOY,
            kilometraje_referencia=0,
        )

        self.assertEqual(resultado.km_restantes, 15000)

    def test_sin_referencia_el_resultado_es_el_de_siempre(self):
        sin_parametro = calcular_estado_mantenimiento(
            self.moto, self.aceite, self.ultimo, hoy=HOY
        )
        con_none = calcular_estado_mantenimiento(
            self.moto, self.aceite, self.ultimo, hoy=HOY, kilometraje_referencia=None
        )

        self.assertEqual(sin_parametro, con_none)
        self.assertEqual(sin_parametro.km_restantes, 3000)
        self.assertEqual(
            construir_estados([self.moto], [self.aceite], hoy=HOY),
            (sin_parametro,),
        )


class ConsultasTests(ProximosCambiosBase):
    def test_dos_consultas_con_una_regla_y_sin_servicios(self):
        self.tipo("Cambio de aceite", intervalo_km=3000)

        with self.assertNumQueries(2):
            self.proximos(kilometraje=14500)

    def test_dos_consultas_con_muchas_reglas_y_servicios(self):
        for indice in range(12):
            tipo = self.tipo(f"Trabajo {indice:02d}", intervalo_km=3000)
            if indice < 10:
                self.registrar(tipo, date(2026, 6, 1), 12000)

        with self.assertNumQueries(2):
            proximos = self.proximos(kilometraje=14500)

        self.assertEqual(len(proximos.filas), 12)

    def test_sin_reglas_hace_una_sola_consulta(self):
        with self.assertNumQueries(1):
            self.proximos()


class ResumenPendientesTests(ProximosCambiosBase):
    def armar_pendientes(self):
        self.filtro = self.tipo("Filtro de aceite", intervalo_km=3000)
        self.aceite = self.tipo("Cambio de aceite", intervalo_km=3000, aviso_km=500)
        self.registrar(self.filtro, date(2026, 6, 1), 11200)
        self.registrar(self.aceite, date(2026, 6, 1), 12000)

    def test_con_pendientes(self):
        self.armar_pendientes()

        proximos = self.proximos(kilometraje=14500)

        self.assertEqual(
            resumen_pendientes(proximos),
            "Quedó pendiente: Filtro de aceite (se pasó por 300 km)"
            " · Cambio de aceite en 500 km.",
        )
        self.assertEqual(proximos.resumen, "1 vencido, 1 dentro del aviso")

    def test_excluir_tipos_saca_un_pendiente(self):
        self.armar_pendientes()
        proximos = self.proximos(kilometraje=14500)

        self.assertEqual(
            resumen_pendientes(proximos, excluir_tipos=(self.filtro.pk,)),
            "Quedó pendiente: Cambio de aceite en 500 km.",
        )

    def test_todo_al_dia_muestra_lo_proximo_de_mayor_avance(self):
        aceite = self.tipo("Cambio de aceite", intervalo_km=4000, aviso_km=500)
        aire = self.tipo("Filtro de aire", intervalo_km=10000)
        self.registrar(aceite, date(2026, 6, 1), 11000)
        self.registrar(aire, date(2026, 6, 1), 12000)

        proximos = self.proximos()

        self.assertEqual(proximos.resumen, "Todo al día")
        self.assertEqual(
            resumen_pendientes(proximos),
            "Todo al día; lo próximo: Cambio de aceite en 3.000 km.",
        )

    def test_excluidos_si_figuran_en_lo_proximo(self):
        aceite = self.tipo("Cambio de aceite", intervalo_km=4000, aviso_km=500)
        self.registrar(aceite, date(2026, 6, 1), 11000)

        proximos = self.proximos()

        self.assertEqual(
            resumen_pendientes(proximos, excluir_tipos=(aceite.pk,)),
            "Todo al día; lo próximo: Cambio de aceite en 3.000 km.",
        )

    def test_si_los_pendientes_se_excluyen_pasa_a_lo_proximo(self):
        self.armar_pendientes()
        aire = self.tipo("Filtro de aire", intervalo_km=10000)
        self.registrar(aire, date(2026, 6, 1), 12000)

        proximos = self.proximos(kilometraje=14500)

        self.assertEqual(
            resumen_pendientes(
                proximos, excluir_tipos=(self.filtro.pk, self.aceite.pk)
            ),
            "Todo al día; lo próximo: Filtro de aire en 7.500 km.",
        )

    def test_sin_reglas_o_sin_filas_calculables_no_devuelve_nada(self):
        sin_reglas = self.proximos()
        self.assertEqual(resumen_pendientes(sin_reglas), "")

        self.tipo("Cambio de aceite", intervalo_km=3000)
        solo_sin_registro = self.proximos()
        self.assertEqual(resumen_pendientes(solo_sin_registro), "")

    def test_tope_de_cuatro_pendientes(self):
        # Referencia 14.500 km, intervalo 1.000 km: tres vencidos y tres avisos.
        casos = (
            ("Tipo A", 12000, 0),  # se pasó por 1.500 km
            ("Tipo B", 12500, 0),  # se pasó por 1.000 km
            ("Tipo C", 13000, 0),  # se pasó por 500 km
            ("Tipo D", 13505, 100),  # en 5 km
            ("Tipo E", 13550, 100),  # en 50 km
            ("Tipo F", 13590, 100),  # en 90 km
        )
        for nombre, ultimo_km, aviso_km in casos:
            tipo = self.tipo(nombre, intervalo_km=1000, aviso_km=aviso_km)
            self.registrar(tipo, date(2026, 6, 1), ultimo_km)

        texto = resumen_pendientes(self.proximos(kilometraje=14500))

        self.assertEqual(
            texto,
            "Quedó pendiente: Tipo A (se pasó por 1.500 km)"
            " · Tipo B (se pasó por 1.000 km)"
            " · Tipo C (se pasó por 500 km)"
            " · Tipo D en 5 km y 2 más.",
        )
