import re
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import Client as TestClient
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio
from apps.servicios.services import leer_referencias_panel
from apps.usuarios.roles import GRUPO_PROPIETARIO

HOY = date(2026, 12, 11)
OOB_VACIO = '<p id="proximos-cambios-estado" hx-swap-oob="innerHTML"></p>'


def buscar(html, patron):
    coincidencia = re.search(patron, html, re.S)
    assert coincidencia, f"no aparece {patron!r} en la página"
    return coincidencia.group(0)


class LeerReferenciasPanelTests(SimpleTestCase):
    def test_kilometraje_solo_acepta_enteros_de_cero_al_maximo(self):
        validos = {"0": 0, "14500": 14500, " 300 ": 300, "9999999": 9999999}
        for texto, esperado in validos.items():
            with self.subTest(texto=texto):
                self.assertEqual(leer_referencias_panel(texto, "", HOY)[0], esperado)

    def test_kilometraje_invalido_se_ignora(self):
        invalidos = (
            "abc", "-5", "1.5", "1,5", "", "   ", None, "10000000", "99999999999",
            "9" * 5000, "²", "٣", "1e3", "+5",
        )
        for texto in invalidos:
            with self.subTest(texto=texto):
                self.assertIsNone(leer_referencias_panel(texto, "", HOY)[0])

    def test_fecha_acepta_iso_entre_2000_y_hoy_mas_un_anio(self):
        validas = {
            "2026-12-11": HOY,
            "2000-01-01": date(2000, 1, 1),
            "2027-12-12": date(2027, 12, 12),  # hoy + 366 días
            " 2026-01-05 ": date(2026, 1, 5),
        }
        for texto, esperada in validas.items():
            with self.subTest(texto=texto):
                self.assertEqual(leer_referencias_panel("", texto, HOY)[1], esperada)

    def test_fecha_invalida_o_fuera_de_rango_se_ignora(self):
        invalidas = (
            "2026-13-45", "x", "", None, "1999-12-31", "2027-12-13", "9999-12-31",
            "0001-01-01", "11/12/2026", "2026-12-11T10:00",
        )
        for texto in invalidas:
            with self.subTest(texto=texto):
                self.assertIsNone(leer_referencias_panel("", texto, HOY)[1])

    def test_sin_hoy_usa_la_fecha_local(self):
        manana = timezone.localdate() + timedelta(days=1)
        self.assertEqual(
            leer_referencias_panel("", manana.isoformat()), (None, manana)
        )


class ProximosCambiosBase(TestCase):
    """Moto con aceite (cada 3.000 km, aviso 500) y filtro (cada 1.000 km, aviso 200), hechos a 12.000 km."""

    @classmethod
    def setUpTestData(cls):
        cls.hoy = timezone.localdate()
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.cliente = Cliente.objects.create(
            nombre="Carlos", apellido="González", telefono="260 4123456"
        )
        cls.moto = Moto.objects.create(
            cliente=cls.cliente, patente="AF123XY", marca="Honda", modelo="Tornado"
        )
        cls.aceite = cls.configurar("Cambio de aceite", intervalo_km=3000, aviso_km=500)
        cls.filtro = cls.configurar("Filtro de aceite", intervalo_km=1000, aviso_km=200)
        cls.aire = TipoMantenimiento.objects.get(nombre="Filtro de aire")
        cls.servicio_base = cls.registrar(cls.moto, 12000, cls.aceite, cls.filtro)
        cls.moto.refresh_from_db()  # Servicio.save() subió el kilometraje con un UPDATE

    @classmethod
    def configurar(cls, nombre, **cambios):
        valores = {
            "activo": True,
            "genera_recordatorio": True,
            "intervalo_meses": None,
            "intervalo_km": None,
            "aviso_dias": 0,
            "aviso_km": 0,
        }
        valores.update(cambios)
        TipoMantenimiento.objects.filter(nombre=nombre).update(**valores)
        return TipoMantenimiento.objects.get(nombre=nombre)

    @classmethod
    def registrar(cls, moto, kilometraje, *tipos, estado=Servicio.Estado.FINALIZADO, dias=30):
        servicio = Servicio.objects.create(
            moto=moto,
            fecha=cls.hoy - timedelta(days=dias),
            kilometraje=kilometraje,
            estado=estado,
        )
        for tipo in tipos:
            MantenimientoRealizado.objects.create(servicio=servicio, tipo_mantenimiento=tipo)
        return servicio

    def setUp(self):
        self.client.force_login(self.usuario)

    def subir_kilometraje(self, kilometraje):
        Moto.objects.filter(pk=self.moto.pk).update(kilometraje_actual=kilometraje)


class ProximosCambiosEndpointTests(ProximosCambiosBase):
    url = None

    def setUp(self):
        super().setUp()
        self.url = reverse("servicios:proximos_cambios")

    def pedir(self, **parametros):
        parametros.setdefault("moto", self.moto.pk)
        return self.client.get(self.url, parametros)

    def test_sin_kilometraje_usa_el_registrado(self):
        response = self.pedir()

        self.assertContains(response, "Según el último kilometraje registrado (12.000 km)")
        self.assertContains(response, "faltan 3.000 km (a los 15.000 km)")
        self.assertNotContains(response, "<!doctype html>")

    def test_con_kilometraje_escrito_calcula_con_ese_valor(self):
        response = self.pedir(kilometraje=14500)

        self.assertContains(response, "Según 14.500 km (+2.500 desde el último registro)")
        self.assertContains(response, "faltan 500 km (a los 15.000 km)")
        self.assertContains(response, "se pasó por 1.500 km (tocaba a los 13.000 km)")

    def test_kilometraje_menor_al_registrado_usa_el_registrado_y_avisa(self):
        response = self.pedir(kilometraje=100)

        self.assertContains(response, "faltan 3.000 km (a los 15.000 km)")
        self.assertContains(response, "El kilometraje escrito es menor al registrado")

    def test_kilometraje_invalido_se_ignora_con_200(self):
        for valor in ("abc", "-5", "1.5", "99999999999", ""):
            with self.subTest(kilometraje=valor):
                response = self.pedir(kilometraje=valor)

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "faltan 3.000 km (a los 15.000 km)")

    def test_fecha_invalida_se_ignora_con_200(self):
        for valor in ("2026-13-45", "x", "1999-01-01", ""):
            with self.subTest(fecha=valor):
                response = self.pedir(fecha=valor)

                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Días calculados al")

    def test_fecha_valida_se_usa_para_los_dias(self):
        self.configurar("Cambio de aceite", intervalo_meses=6, aviso_dias=30)
        futura = (self.hoy + timedelta(days=100)).isoformat()

        response = self.pedir(fecha=futura)

        self.assertContains(response, "Días calculados al")

    def test_moto_vacia_solo_limpia_el_panel_y_el_resumen(self):
        response = self.client.get(self.url, {"moto": "", "kilometraje": "14500"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode(), OOB_VACIO)
        self.assertEqual(self.client.get(self.url).content.decode(), OOB_VACIO)

    def test_moto_no_disponible_devuelve_404(self):
        archivada = Moto.objects.create(
            cliente=self.cliente, marca="Yamaha", modelo="FZ", activo=False
        )
        cliente_archivado = Cliente.objects.create(nombre="Ana", apellido="Pérez")
        de_cliente_archivado = Moto.objects.create(
            cliente=cliente_archivado, marca="Suzuki", modelo="GN"
        )
        Cliente.objects.filter(pk=cliente_archivado.pk).update(activo=False)

        for nombre, moto in {
            "no numérica": "abc",
            "inexistente": 999999,
            "fuera de rango": "99999999999999999999",
            "archivada": archivada.pk,
            "de cliente archivado": de_cliente_archivado.pk,
        }.items():
            with self.subTest(moto=nombre):
                self.assertEqual(self.pedir(moto=moto).status_code, 404)

    def test_exige_login_y_solo_acepta_get(self):
        anonimo = TestClient().get(self.url, {"moto": self.moto.pk})

        self.assertEqual(anonimo.status_code, 302)
        self.assertTrue(anonimo.url.startswith(reverse("login")))
        self.assertEqual(self.client.post(self.url, {"moto": self.moto.pk}).status_code, 405)

    def test_incluye_el_resumen_para_lectores_de_pantalla_fuera_de_banda(self):
        self.subir_kilometraje(14500)

        response = self.pedir()

        self.assertContains(
            response,
            '<p id="proximos-cambios-estado" hx-swap-oob="innerHTML">1 vencido, 1 dentro del aviso</p>',
            html=True,
        )

    def test_fila_con_botones_solo_para_vencidos_y_avisos(self):
        self.subir_kilometraje(14500)

        html = self.pedir().content.decode()

        self.assertEqual(
            sorted(re.findall(r'data-hacer-hoy="(\d+)"', html)),
            sorted([str(self.aceite.pk), str(self.filtro.pk)]),
        )
        self.assertIn(f'data-fila-tipo="{self.filtro.pk}"', html)
        self.assertIn('data-estado="vencido"', html)
        self.assertIn('data-estado="aviso"', html)
        self.assertIn("status-danger", html)
        self.assertIn("status-warning", html)

    def test_configurar_reglas_solo_para_el_propietario(self):
        comun = self.pedir()
        self.assertNotContains(comun, "Configurar reglas")

        propietario = get_user_model().objects.create_user(username="duenio", password="x")
        propietario.groups.add(Group.objects.get_or_create(name=GRUPO_PROPIETARIO)[0])
        superusuario = get_user_model().objects.create_superuser(
            username="admin", password="x"
        )
        for usuario in (propietario, superusuario):
            with self.subTest(usuario=usuario.username):
                self.client.force_login(usuario)
                response = self.pedir()
                self.assertContains(response, "Configurar reglas")
                self.assertContains(response, reverse("mantenimientos:configuracion"))

    def test_sin_reglas_explica_que_no_hay_nada_para_calcular(self):
        TipoMantenimiento.objects.update(genera_recordatorio=False)

        comun = self.pedir()
        self.client.force_login(
            get_user_model().objects.create_superuser(username="admin", password="x")
        )
        propietario = self.pedir()

        self.assertContains(comun, "Todavía no hay nada para calcular")
        self.assertContains(comun, "Pedile al propietario que configure los intervalos.")
        self.assertNotContains(comun, "Configurar reglas")
        self.assertNotContains(comun, "<li")
        self.assertContains(propietario, "Configurar reglas")
        self.assertNotContains(propietario, "Pedile al propietario")

    def test_lista_los_tipos_que_no_se_calculan(self):
        response = self.pedir()

        self.assertContains(
            response,
            "No se calculan porque no participan en alertas o no tienen intervalo: Batería",
        )
        self.assertNotContains(response, "intervalo: Cambio de aceite")

    def test_el_texto_de_la_base_se_escapa(self):
        TipoMantenimiento.objects.filter(pk=self.aire.pk).update(
            nombre="<script>alert(1)</script>"
        )

        response = self.pedir()

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def consultas(self, **parametros):
        with CaptureQueriesContext(connection) as capturadas:
            response = self.pedir(**parametros)
        self.assertEqual(response.status_code, 200)
        return len(capturadas)

    def test_cantidad_fija_de_consultas(self):
        self.pedir()  # calienta cachés

        # sesión, usuario, grupos del usuario, moto, tipos activos y últimos mantenimientos.
        with self.assertNumQueries(6):
            self.pedir(kilometraje=14500)

    def test_las_consultas_no_crecen_con_las_reglas_ni_con_los_servicios(self):
        TipoMantenimiento.objects.exclude(pk=self.aceite.pk).update(genera_recordatorio=False)
        self.pedir()
        con_una_regla = self.consultas()

        TipoMantenimiento.objects.update(
            genera_recordatorio=True, intervalo_km=3000, aviso_km=500
        )
        con_muchas_reglas = self.consultas()

        tipos = list(TipoMantenimiento.objects.all()[:10])
        Servicio.objects.all().delete()
        self.subir_kilometraje(12000)
        sin_servicios = self.consultas()
        for indice, tipo in enumerate(tipos):
            self.registrar(self.moto, 12000 + indice, tipo, dias=indice + 1)
        con_servicios = self.consultas()

        self.assertEqual(
            {con_una_regla, con_muchas_reglas, sin_servicios, con_servicios}, {6}
        )


class AltaConPanelTests(ProximosCambiosBase):
    def alta(self, **parametros):
        return self.client.get(reverse("servicios:create"), parametros)

    def datos_servicio(self, **cambios):
        datos = {
            "moto": self.moto.pk,
            "fecha": self.hoy.isoformat(),
            "kilometraje": 14500,
            "estado": Servicio.Estado.FINALIZADO,
            "mantenimientos": [],
            "trabajos_adicionales": "",
            "observaciones": "",
            "precio_total": "",
        }
        datos.update(cambios)
        return datos

    def panel(self, html):
        return buscar(html, r'<div id="proximos-cambios".*?</section>')

    def test_con_moto_precargada_trae_el_panel_calculado_con_el_kilometraje_registrado(self):
        html = self.alta(moto=self.moto.pk).content.decode()

        panel = self.panel(html)
        self.assertIn("Según el último kilometraje registrado (12.000 km)", panel)
        self.assertIn("faltan 3.000 km (a los 15.000 km)", panel)
        self.assertIn(
            '<p id="proximos-cambios-estado" class="visually-hidden" role="status" aria-live="polite">Todo al día</p>',
            html,
        )

    def test_el_contenedor_se_actualiza_con_htmx_desde_la_moto_la_fecha_y_el_kilometraje(self):
        html = self.alta(moto=self.moto.pk).content.decode()

        contenedor = buscar(html, r'<div id="proximos-cambios"[^>]*>')
        self.assertIn(f'hx-get="{reverse("servicios:proximos_cambios")}"', contenedor)
        self.assertIn(
            'hx-trigger="change from:#id_moto, change from:#id_fecha, input delay:300ms from:#id_kilometraje"',
            contenedor,
        )
        self.assertIn('hx-include="#id_moto, #id_fecha, #id_kilometraje"', contenedor)
        self.assertIn('hx-sync="this:replace"', contenedor)
        self.assertIn('hx-swap="innerHTML"', contenedor)
        self.assertIn("data-proximos-cambios", contenedor)

    def test_el_panel_va_entre_los_datos_y_los_mantenimientos(self):
        html = self.alta(moto=self.moto.pk).content.decode()

        self.assertLess(html.index('id="datos-servicio"'), html.index('id="proximos-cambios-titulo"'))
        self.assertLess(
            html.index('id="proximos-cambios-titulo"'), html.index('id="trabajos-servicio"')
        )

    def test_hacerlo_hoy_apunta_a_una_casilla_de_la_grilla(self):
        self.subir_kilometraje(14500)

        html = self.alta(moto=self.moto.pk).content.decode()

        botones = re.findall(r'data-hacer-hoy="(\d+)"', html)
        self.assertEqual(
            sorted(botones), sorted([str(self.aceite.pk), str(self.filtro.pk)])
        )
        for tipo_id in botones:
            with self.subTest(tipo=tipo_id):
                self.assertRegex(
                    html, rf'<input type="checkbox" name="mantenimientos" value="{tipo_id}"'
                )

    def test_sin_moto_el_contenedor_existe_y_no_tiene_hijos(self):
        html = self.alta().content.decode()

        self.assertRegex(html, r'<div id="proximos-cambios"[^>]*></div>')
        self.assertIn('id="proximos-cambios-estado"', html)
        self.assertNotIn("proximos-encabezado", html)

    def test_post_invalido_conserva_el_panel_calculado_con_el_kilometraje_escrito(self):
        casos = {
            "falta la fecha": {"fecha": ""},
            "otro sin texto": {"otro_trabajo": "on", "trabajos_adicionales": ""},
        }
        for nombre, cambios in casos.items():
            with self.subTest(caso=nombre):
                response = self.client.post(
                    reverse("servicios:create"), self.datos_servicio(**cambios)
                )
                html = response.content.decode()

                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.context["form"].is_valid())
                panel = self.panel(html)
                self.assertIn("Según 14.500 km (+2.500 desde el último registro)", panel)
                self.assertIn("faltan 500 km (a los 15.000 km)", panel)

    def test_post_invalido_con_datos_basura_no_rompe_el_panel(self):
        response = self.client.post(
            reverse("servicios:create"),
            self.datos_servicio(kilometraje="abc", fecha="2026-13-45"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Según el último kilometraje registrado", self.panel(response.content.decode()))

    def test_la_edicion_no_tiene_panel(self):
        servicio = self.servicio_base

        response = self.client.get(reverse("servicios:update", args=(servicio.pk,)))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "proximos-cambios")
        self.assertNotContains(response, "Próximos cambios")

    def test_el_campo_moto_se_sincroniza_con_la_ultima_eleccion(self):
        html = self.alta().content.decode()

        campo = buscar(html, r'<input[^>]*name="moto"[^>]*>')
        self.assertIn('hx-sync="this:replace"', campo)
        self.assertIn('hx-target="#moto-contexto"', campo)

    def test_una_sola_tarjeta_de_moto_dentro_de_la_fila_elegida(self):
        response = self.alta(moto=self.moto.pk)
        html = response.content.decode()

        elegida = buscar(
            html,
            r'<div class="moto-elegida" data-moto-elegida>.*?data-moto-cambiar>Cambiar</a>',
        )
        self.assertIn('<div id="moto-contexto" data-moto-resumen>', elegida)
        self.assertIn('data-kilometraje-actual="12000"', elegida)
        self.assertIn("Propietario actual · Carlos González", elegida)
        self.assertIn("Último kilometraje · 12.000 km", elegida)
        self.assertEqual(html.count('class="plate-chip"'), 1)
        self.assertIn('<span class="plate-chip">AF123XY</span>', elegida)
        self.assertEqual(html.count('id="moto-contexto"'), 1)
        self.assertNotContains(response, "moto-context-card")
        self.assertNotRegex(elegida, r'aria-live|role="status"')

    def test_moto_sin_kilometraje_ni_patente_se_describe_sin_dato(self):
        sin_datos = Moto.objects.create(cliente=self.cliente, marca="Zanella", modelo="ZB")

        html = self.alta(moto=sin_datos.pk).content.decode()

        elegida = buscar(html, r'<div id="moto-contexto" data-moto-resumen>.*?</div>')
        self.assertIn("Sin patente", elegida)
        self.assertIn("Sin kilometraje registrado", elegida)
        self.assertNotIn("data-kilometraje-actual", elegida)
        self.assertIn("La moto no tiene kilometraje registrado", self.panel(html))

    def test_el_endpoint_de_contexto_devuelve_la_tarjeta_nueva(self):
        response = self.client.get(
            reverse("servicios:moto_context"), {"moto": self.moto.pk}, HTTP_HX_REQUEST="true"
        )

        self.assertContains(response, 'data-kilometraje-actual="12000"')
        self.assertContains(response, "Propietario actual · Carlos González")
        self.assertContains(response, 'class="moto-resumen moto-resumen--tarjeta"')
        self.assertNotContains(response, "moto-context-card")
        self.assertEqual(self.client.get(reverse("servicios:moto_context")).content, b"")

    def test_la_edicion_conserva_su_tarjeta_de_contexto(self):
        response = self.client.get(reverse("servicios:update", args=(self.servicio_base.pk,)))
        html = response.content.decode()

        self.assertContains(response, "moto-context-card")
        self.assertEqual(html.count('id="moto-contexto"'), 1)
        self.assertNotContains(response, "moto-resumen--tarjeta")

    def test_el_kilometraje_menor_sigue_pidiendo_confirmacion(self):
        response = self.client.post(
            reverse("servicios:create"), self.datos_servicio(kilometraje=5000)
        )
        html = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Servicio.objects.count(), 1)
        self.assertIn("Confirmá el kilometraje menor", html)
        self.assertIn('data-revelar-si-menor="id_kilometraje"', html)
        # La confirmación sigue visible y el panel no se rompe por un kilometraje menor.
        self.assertIn("El kilometraje escrito es menor al registrado", self.panel(html))


class MensajeAlRegistrarTests(ProximosCambiosBase):
    def registrar_por_post(self, **cambios):
        datos = {
            "moto": self.moto.pk,
            "fecha": self.hoy.isoformat(),
            "kilometraje": 14500,
            "estado": Servicio.Estado.FINALIZADO,
            "mantenimientos": [],
            "trabajos_adicionales": "",
            "observaciones": "",
            "precio_total": "",
        }
        datos.update(cambios)
        response = self.client.post(reverse("servicios:create"), datos, follow=True)
        servicio = Servicio.objects.exclude(pk=self.servicio_base.pk).get()
        self.assertRedirects(response, reverse("servicios:detail", args=(servicio.pk,)))
        mensajes = [str(mensaje) for mensaje in response.context["messages"]]
        self.assertEqual(len(mensajes), 1)
        return mensajes[0]

    PENDIENTES = (
        "Servicio registrado. Quedó pendiente: "
        "Filtro de aceite (se pasó por 1.500 km) · Cambio de aceite en 500 km."
    )

    def test_resume_lo_pendiente_con_el_kilometraje_del_servicio_recien_guardado(self):
        mensaje = self.registrar_por_post(mantenimientos=[self.aire.pk])

        self.assertEqual(mensaje, self.PENDIENTES)

    def test_sin_marcar_nada_el_kilometraje_nuevo_cuenta_aunque_la_moto_en_memoria_sea_vieja(self):
        # Con el kilometraje viejo (12.000) daría "Todo al día": el aviso del aceite sale
        # solo si el cálculo usa los 14.500 del servicio.
        mensaje = self.registrar_por_post()

        self.assertEqual(mensaje, self.PENDIENTES)
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.kilometraje_actual, 14500)

    def test_todo_al_dia_muestra_lo_proximo(self):
        mensaje = self.registrar_por_post(mantenimientos=[self.aceite.pk, self.filtro.pk])

        self.assertEqual(
            mensaje,
            "Servicio registrado. Todo al día; lo próximo: Cambio de aceite en 3.000 km.",
        )

    def test_lo_hecho_en_un_servicio_abierto_no_figura_como_pendiente(self):
        # Un servicio ABIERTO no reinicia el ciclo en la base: sin la exclusión, el aceite
        # seguiría apareciendo como "en 500 km".
        mensaje = self.registrar_por_post(
            estado=Servicio.Estado.ABIERTO, mantenimientos=[self.aceite.pk]
        )

        self.assertEqual(
            mensaje,
            "Servicio registrado. Quedó pendiente: Filtro de aceite (se pasó por 1.500 km).",
        )

    def test_servicio_cancelado_no_excluye_lo_marcado_ni_sube_el_kilometraje(self):
        self.subir_kilometraje(14500)

        mensaje = self.registrar_por_post(
            estado=Servicio.Estado.CANCELADO, kilometraje=15000, mantenimientos=[self.aceite.pk]
        )

        self.assertEqual(mensaje, self.PENDIENTES)
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.kilometraje_actual, 14500)

    def test_sin_reglas_con_intervalo_el_mensaje_es_el_simple(self):
        TipoMantenimiento.objects.update(genera_recordatorio=False)

        mensaje = self.registrar_por_post(mantenimientos=[self.aceite.pk])

        self.assertEqual(mensaje, "Servicio registrado.")

    def test_la_edicion_mantiene_su_mensaje(self):
        servicio = self.servicio_base
        response = self.client.post(
            reverse("servicios:update", args=(servicio.pk,)),
            {
                "fecha": servicio.fecha.isoformat(),
                "kilometraje": 12000,
                "estado": Servicio.Estado.FINALIZADO,
                "mantenimientos": [self.aceite.pk, self.filtro.pk],
                "trabajos_adicionales": "",
                "observaciones": "",
                "precio_total": "",
            },
            follow=True,
        )

        self.assertEqual(
            [str(mensaje) for mensaje in response.context["messages"]],
            ["Servicio actualizado correctamente."],
        )
