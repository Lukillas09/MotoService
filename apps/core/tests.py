import json
import re
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse
from django.utils import timezone
from django.views.defaults import (
    bad_request,
    page_not_found,
    permission_denied,
    server_error,
)

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio
from config.version import APP_VERSION

from .context_processors import app_version
from .templatetags.formato import mantenimiento_badge


ARCHIVOS_CSS = ("tokens", "base", "components", "pages", "responsive", "utilities")


def css_completo():
    """Los archivos de static/css en el orden de carga de base.html."""
    return "\n".join(
        (settings.BASE_DIR / "static" / "css" / f"{nombre}.css").read_text(encoding="utf-8")
        for nombre in ARCHIVOS_CSS
    )


def cuerpo_entre_llaves(css, abre):
    """Texto entre la llave que está en `abre` y su pareja, y la posición que le sigue."""
    nivel = 0
    for posicion in range(abre, len(css)):
        if css[posicion] == "{":
            nivel += 1
        elif css[posicion] == "}":
            nivel -= 1
            if nivel == 0:
                return css[abre + 1 : posicion], posicion + 1
    raise AssertionError("El CSS tiene una llave sin cerrar.")


def separar_movimiento_reducido(css):
    """Devuelve (cuerpos de los bloques `reduce`, el resto del CSS), sin comentarios."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    cuerpos, resto, desde = [], [], 0
    # `reduce` y no `no-preference`: este último no apaga nada.
    for bloque in re.finditer(r"@media[^{]*prefers-reduced-motion:\s*reduce[^{]*\{", css):
        if bloque.start() < desde:
            continue
        cuerpo, desde_siguiente = cuerpo_entre_llaves(css, bloque.end() - 1)
        cuerpos.append(cuerpo)
        resto.append(css[desde : bloque.start()])
        desde = desde_siguiente
    resto.append(css[desde:])
    return "\n".join(cuerpos), "\n".join(resto)


# Propiedades que mueven, escalan o redibujan: en reducido, los keyframes que las usan se reemplazan.
PROPIEDADES_DE_MOVIMIENTO = re.compile(
    r"(?<![\w-])(?:transform|translate|scale|rotate|filter|stroke-dash[\w-]*|box-shadow|width|height|top|left)\s*:"
)
# Bucles que no se reemplazan por un fundido: en reducido quedan quietos.
KEYFRAMES_DE_BUCLE = {"loading-bar", "punto-vivo"}


class MantenimientoBadgeTests(SimpleTestCase):
    def test_estados_sin_urgencia_usan_cartel_calmo(self):
        for estado in ("AL_DIA", "SIN_REGISTRO", "DATOS_INSUFICIENTES"):
            with self.subTest(estado=estado):
                self.assertIn("status-calm", mantenimiento_badge(estado))

    def test_estados_urgentes_no_usan_cartel_calmo(self):
        for estado in ("VENCIDO", "PROXIMO"):
            with self.subTest(estado=estado):
                self.assertNotIn("status-calm", mantenimiento_badge(estado))


class VersionConfigurationTests(SimpleTestCase):
    def test_app_version_oficial(self):
        self.assertEqual(APP_VERSION, "1.3.7")

    def test_context_processor_expone_version(self):
        request = RequestFactory().get("/")

        self.assertEqual(app_version(request), {"app_version": APP_VERSION})


class VersionRenderingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="version-test",
            password="clave-segura",
        )

    def test_dashboard_autenticado_muestra_version(self):
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MotoService · v1.3.7", count=1)
        self.assertContains(response, 'class="app-version"', count=1)
        self.assertContains(
            response,
            'aria-label="Versión de MotoService 1.3.7"',
        )

    def test_login_publico_muestra_version(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MotoService · v1.3.7", count=1)
        self.assertContains(response, 'class="app-version"', count=1)
        self.assertContains(response, 'class="app-public')
        self.assertNotContains(response, 'class="mobile-bottom-nav"')


class LoginMostrarContrasenaTests(TestCase):
    def test_login_ofrece_boton_para_ver_la_contrasena(self):
        response = self.client.get(reverse("login"))

        # El campo sigue siendo de tipo password y el botón nace oculto: sin JavaScript no se ve.
        self.assertContains(response, 'type="password"', count=1)
        self.assertContains(response, "data-password-toggle", count=1)
        self.assertContains(response, 'aria-controls="id_password"')
        self.assertContains(response, 'aria-pressed="false"')
        # Al verla como texto, el teclado del celular no debe corregirle ni capitalizarle nada.
        self.assertContains(response, 'autocapitalize="none" autocorrect="off" spellcheck="false"')
        self.assertContains(response, 'aria-label="Mostrar contraseña" hidden')


class AvisoDerechosTests(TestCase):
    AVISO = "© 2026 Lucas Martínez · MotoService™ · Todos los derechos reservados"

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="aviso-test",
            password="clave-segura",
        )

    def test_login_muestra_aviso_de_titularidad(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, self.AVISO, count=1)
        self.assertContains(response, 'class="app-version"', count=1)

    def test_guia_y_sus_temas_muestran_aviso_de_titularidad(self):
        self.client.force_login(self.usuario)

        for url in (
            reverse("core:guia"),
            reverse("core:guia_tema", args=["primeros-pasos"]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertContains(response, self.AVISO, count=1)
                self.assertContains(response, 'class="app-version"', count=1)

    def test_dashboard_no_repite_el_aviso(self):
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertNotContains(response, self.AVISO)


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )

    def test_dashboard_requiere_login(self):
        response = self.client.get(reverse("core:dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('core:dashboard')}",
        )

    def test_dashboard_no_muestra_conteos_de_clientes_ni_motos(self):
        activo = Cliente.objects.create(nombre="Carlos")
        Moto.objects.create(cliente=activo, marca="Honda", modelo="Wave")
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MotoService")
        self.assertEqual(len(response.context["cards"]), 2)
        self.assertEqual(
            [card["label"] for card in response.context["cards"]],
            ["Mantenimientos vencidos", "Próximos mantenimientos"],
        )
        self.assertNotContains(response, 'aria-label="Clientes:')
        self.assertNotContains(response, 'aria-label="Motos:')
        self.assertTemplateUsed(response, "core/dashboard.html")

    def test_dashboard_no_repite_la_lupa_movil(self):
        self.client.force_login(self.usuario)

        inicio = self.client.get(reverse("core:dashboard"))
        clientes = self.client.get(reverse("clientes:list"))

        self.assertNotContains(inicio, "mobile-search-link")
        self.assertContains(clientes, "mobile-search-link")

    def test_dashboard_incluye_navegacion_responsive_y_busqueda_global(self):
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))
        contenido = response.content.decode("utf-8")

        self.assertContains(response, 'class="desktop-sidebar"')
        self.assertContains(response, 'class="mobile-bottom-nav"')
        self.assertContains(response, 'class="topbar-search"')
        # Barra lateral, navegación móvil y la celda «En el taller».
        self.assertEqual(contenido.count("icons/ui.svg#moto-solid"), 3)
        self.assertGreaterEqual(contenido.count("icons/ui.svg#service-gear"), 3)
        self.assertNotIn("icons/ui.svg#motorcycle", contenido)
        self.assertNotIn("icons/ui.svg#tools", contenido)
        # Las motos no llevan foto ni ilustración genérica.
        self.assertNotIn("moto-generic", contenido)
        self.assertFalse((settings.BASE_DIR / "static" / "images").exists())
        self.assertContains(response, "icons/motoservice-mark-96.png")

    def test_barra_inferior_muestra_la_palabra_del_boton_de_servicio(self):
        self.client.force_login(self.usuario)

        contenido = self.client.get(reverse("core:dashboard")).content.decode("utf-8")
        inicio = contenido.index('<a class="mobile-nav-action"')
        accion = contenido[inicio : contenido.index("</a>", inicio)]

        self.assertIn('aria-label="Nuevo servicio"', accion)
        self.assertIn('<span class="mobile-nav-action-pill" aria-hidden="true">', accion)
        self.assertIn("<span>Servicio</span>", accion)
        self.assertNotIn("visually-hidden", accion)

    def test_busqueda_global_encuentra_clientes_y_motos(self):
        cliente = Cliente.objects.create(
            nombre="Carlos", apellido="González", telefono="260 4123456"
        )
        Moto.objects.create(
            cliente=cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado",
        )
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:search"), {"q": "Carlos"})

        self.assertContains(response, "Carlos González")
        self.assertContains(response, "Honda Tornado")
        self.assertContains(response, 'href="tel:2604123456"')
        self.assertContains(response, 'href="https://wa.me/5492604123456"')

    def test_busqueda_global_requiere_login(self):
        response = self.client.get(reverse("core:search"), {"q": "Honda"})

        self.assertEqual(response.status_code, 302)
        destino = urlparse(response.url)
        self.assertEqual(destino.path, reverse("login"))
        self.assertEqual(parse_qs(destino.query)["next"], ["/buscar/?q=Honda"])

    def test_dashboard_antepone_el_estado_de_servicios_no_finalizados(self):
        cliente = Cliente.objects.create(nombre="Carlos")
        moto = Moto.objects.create(cliente=cliente, marca="Honda", modelo="Wave")
        Servicio.objects.create(moto=moto, estado=Servicio.Estado.ABIERTO)
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        # Va antes del nombre: la línea se recorta con elipsis por el final.
        self.assertContains(response, '<span class="d-sm-none">Abierto · </span>Carlos')

    def test_dashboard_no_marca_el_estado_de_un_servicio_finalizado(self):
        cliente = Cliente.objects.create(nombre="Carlos")
        moto = Moto.objects.create(cliente=cliente, marca="Honda", modelo="Wave")
        Servicio.objects.create(moto=moto)
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        # Sin estado que mostrar no se dibuja la columna lateral de la fila.
        self.assertContains(response, 'class="recent-service ')
        self.assertNotContains(response, "recent-service-side")
        self.assertNotContains(response, ">Finalizado</span>")

    def test_dashboard_marca_solo_los_servicios_abiertos_y_cancelados(self):
        cliente = Cliente.objects.create(nombre="Carlos")
        moto = Moto.objects.create(cliente=cliente, marca="Honda", modelo="Wave")
        Servicio.objects.create(moto=moto)
        Servicio.objects.create(moto=moto, estado=Servicio.Estado.ABIERTO)
        Servicio.objects.create(moto=moto, estado=Servicio.Estado.CANCELADO)
        self.client.force_login(self.usuario)

        html = self.client.get(reverse("core:dashboard")).content.decode()

        self.assertEqual(html.count('class="recent-service-side"'), 2)
        self.assertIn(">Abierto</span>", html)
        self.assertIn(">Cancelado</span>", html)
        self.assertNotIn(">Finalizado</span>", html)

    def test_dashboard_muestra_solo_los_ultimos_cinco_servicios(self):
        cliente = Cliente.objects.create(nombre="Carlos")
        moto = Moto.objects.create(cliente=cliente, marca="Honda", modelo="Wave")
        servicios = [Servicio.objects.create(moto=moto) for _ in range(6)]
        MantenimientoRealizado.objects.create(
            servicio=servicios[-1],
            tipo_mantenimiento=TipoMantenimiento.objects.get(
                nombre="Cambio de aceite"
            ),
        )
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(
            list(response.context["ultimos_servicios"]),
            servicios[:0:-1],
        )
        self.assertContains(response, "+ Servicio")
        self.assertContains(response, "Cambio de aceite")

    def test_dashboard_muestra_conteos_reales_y_prioriza_vencidos(self):
        aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        aceite.genera_recordatorio = True
        aceite.intervalo_km = 5000
        aceite.aviso_km = 500
        aceite.save()
        cadena = TipoMantenimiento.objects.get(nombre="Cadena / transmisión")
        cadena.genera_recordatorio = True
        cadena.intervalo_km = 5000
        cadena.aviso_km = 500
        cadena.save()
        sin_registro = TipoMantenimiento.objects.get(nombre="Batería")
        sin_registro.genera_recordatorio = True
        sin_registro.intervalo_meses = 12
        sin_registro.save()
        cliente = Cliente.objects.create(nombre="Carlos")
        moto_vencida = Moto.objects.create(
            cliente=cliente,
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=20000,
        )
        moto_proxima = Moto.objects.create(
            cliente=cliente,
            marca="Yamaha",
            modelo="FZ",
            kilometraje_actual=14600,
        )
        servicio_vencido = Servicio.objects.create(
            moto=moto_vencida,
            fecha=timezone.localdate(),
            kilometraje=10000,
        )
        servicio_proximo = Servicio.objects.create(
            moto=moto_proxima,
            fecha=timezone.localdate(),
            kilometraje=10000,
        )
        MantenimientoRealizado.objects.create(
            servicio=servicio_vencido,
            tipo_mantenimiento=aceite,
        )
        MantenimientoRealizado.objects.create(
            servicio=servicio_proximo,
            tipo_mantenimiento=cadena,
        )
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.context["cards"][0]["value"], 1)
        self.assertEqual(response.context["cards"][1]["value"], 1)
        self.assertEqual(len(response.context["alertas_prioritarias"]), 2)
        self.assertEqual(
            response.context["alertas_prioritarias"][0].moto,
            moto_vencida,
        )
        self.assertContains(response, "Ver todas las alertas")

    def test_dashboard_limita_alertas_prioritarias_a_cinco(self):
        tipo = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        tipo.genera_recordatorio = True
        tipo.intervalo_km = 1000
        tipo.save()
        cliente = Cliente.objects.create(nombre="Lucía")
        for indice in range(6):
            moto = Moto.objects.create(
                cliente=cliente,
                marca="Honda",
                modelo=f"Wave {indice}",
                kilometraje_actual=3000,
            )
            servicio = Servicio.objects.create(
                moto=moto,
                fecha=timezone.localdate(),
                kilometraje=1000,
            )
            MantenimientoRealizado.objects.create(
                servicio=servicio,
                tipo_mantenimiento=tipo,
            )
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.context["cards"][0]["value"], 6)
        self.assertEqual(len(response.context["alertas_prioritarias"]), 5)


class AuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )

    def test_login_y_logout(self):
        login_response = self.client.post(
            reverse("login"),
            {"username": "mecanico", "password": "clave-segura"},
        )
        self.assertRedirects(login_response, reverse("core:dashboard"))

        logout_response = self.client.post(reverse("logout"))
        self.assertRedirects(logout_response, reverse("login"))

    def test_login_es_publico_y_admin_sigue_disponible(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="login-shell"')
        self.assertContains(response, "icons/motoservice-mark-96.png")
        self.assertContains(response, "icons/favicon-32.png")
        self.assertNotContains(response, 'class="desktop-sidebar"')
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_login_rechaza_redireccion_externa(self):
        response = self.client.post(
            f'{reverse("login")}?next=https://example.com/salida',
            {"username": "mecanico", "password": "clave-segura"},
        )

        self.assertRedirects(response, reverse("core:dashboard"))


class ProductionReadinessTests(TestCase):
    def test_urls_compartidas_de_mantenimientos_resuelven_sin_colisiones(self):
        casos = {
            "/mantenimientos/": "notificaciones:alertas",
            "/mantenimientos/1/2/contactar/": "notificaciones:contactar",
            "/mantenimientos/configuracion/": "mantenimientos:configuracion",
            "/mantenimientos/configuracion/nuevo/": "mantenimientos:tipo_create",
        }

        for ruta, vista_esperada in casos.items():
            with self.subTest(ruta=ruta):
                self.assertEqual(resolve(ruta).view_name, vista_esperada)

    def test_configuracion_de_tests_usa_solo_la_url_de_tests_opcional(self):
        if settings.TEST_DATABASE_URL:
            self.assertEqual(
                settings.DATABASES["default"]["ENGINE"],
                "django.db.backends.postgresql",
            )
        else:
            self.assertEqual(
                settings.DATABASES["default"]["ENGINE"],
                "django.db.backends.sqlite3",
            )
            self.assertIn("memory", str(settings.DATABASES["default"]["NAME"]))

    def test_staticfiles_de_tests_no_requiere_manifiesto_de_produccion(self):
        self.assertEqual(
            settings.STORAGES["staticfiles"]["BACKEND"],
            "django.contrib.staticfiles.storage.StaticFilesStorage",
        )
        self.assertFalse(hasattr(settings, "STATICFILES_STORAGE"))

    def test_manifest_pwa_es_valido_y_sus_iconos_existen(self):
        manifest_path = settings.BASE_DIR / "static" / "manifest.webmanifest"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["scope"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertTrue(manifest["icons"])
        for icono in manifest["icons"]:
            ruta_relativa = icono["src"].removeprefix("/static/")
            self.assertTrue((settings.BASE_DIR / "static" / ruta_relativa).is_file())

        iconos_png = [
            icono for icono in manifest["icons"] if icono["type"] == "image/png"
        ]
        self.assertIn("192x192", {icono["sizes"] for icono in iconos_png})
        self.assertIn("512x512", {icono["sizes"] for icono in iconos_png})
        self.assertIn(
            "/static/icons/icon-512.png",
            {icono["src"] for icono in iconos_png},
        )
        self.assertEqual(
            {
                (icono["src"], icono["sizes"], icono["purpose"])
                for icono in iconos_png
            },
            {
                ("/static/icons/icon-192.png", "192x192", "any"),
                ("/static/icons/icon-512.png", "512x512", "any"),
                ("/static/icons/icon-maskable-192.png", "192x192", "maskable"),
                ("/static/icons/icon-maskable-512.png", "512x512", "maskable"),
            },
        )
        for icono in iconos_png:
            dimensiones = icono["sizes"]
            ruta = settings.BASE_DIR / "static" / icono["src"].removeprefix(
                "/static/"
            )
            contenido = ruta.read_bytes()
            self.assertEqual(contenido[:8], b"\x89PNG\r\n\x1a\n")
            ancho = int.from_bytes(contenido[16:20], "big")
            alto = int.from_bytes(contenido[20:24], "big")
            esperado = int(dimensiones.split("x", maxsplit=1)[0])
            self.assertEqual((ancho, alto), (esperado, esperado))

        apple_icon = settings.BASE_DIR / "static" / "icons" / "apple-touch-icon.png"
        self.assertTrue(apple_icon.is_file())
        apple_data = apple_icon.read_bytes()
        self.assertEqual(
            (
                int.from_bytes(apple_data[16:20], "big"),
                int.from_bytes(apple_data[20:24], "big"),
            ),
            (180, 180),
        )

        favicon = settings.BASE_DIR / "static" / "icons" / "favicon-32.png"
        favicon_data = favicon.read_bytes()
        self.assertEqual(favicon_data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(
            (
                int.from_bytes(favicon_data[16:20], "big"),
                int.from_bytes(favicon_data[20:24], "big"),
            ),
            (32, 32),
        )

    def test_assets_de_identidad_son_locales_optimizados_y_reutilizables(self):
        static_dir = settings.BASE_DIR / "static"
        assets = {
            "master": static_dir / "icons" / "motoservice-mark.png",
            "interfaz": static_dir / "icons" / "motoservice-mark-96.png",
            "sprite": static_dir / "icons" / "ui.svg",
        }
        for asset in assets.values():
            self.assertTrue(asset.is_file(), asset)

        for nombre, dimensiones in {
            "master": (1024, 1024),
            "interfaz": (96, 96),
        }.items():
            contenido = assets[nombre].read_bytes()
            self.assertEqual(contenido[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(
                (
                    int.from_bytes(contenido[16:20], "big"),
                    int.from_bytes(contenido[20:24], "big"),
                ),
                dimensiones,
            )

        self.assertLess(assets["master"].stat().st_size, 1_000_000)
        sprite = assets["sprite"].read_text(encoding="utf-8")
        self.assertIn('id="moto-solid"', sprite)
        self.assertIn('id="service-gear"', sprite)
        self.assertNotIn('id="motorcycle"', sprite)
        self.assertNotIn('id="tools"', sprite)
        for symbol_id in ("moto-solid", "service-gear"):
            self.assertIn(
                f'<symbol id="{symbol_id}" viewBox="0 0 24 24" '
                'fill="currentColor" stroke="none">',
                sprite,
            )

    def test_css_se_carga_en_orden_y_completo_desde_base_y_service_worker(self):
        from apps.core.pwa import RECURSOS_PRECARGADOS

        base = (settings.BASE_DIR / "templates" / "base.html").read_text(encoding="utf-8")
        enlazados = re.findall(r"\{% static 'css/([\w-]+)\.css' %\}", base)
        en_disco = sorted(
            archivo.stem for archivo in (settings.BASE_DIR / "static" / "css").glob("*.css")
        )

        self.assertEqual(enlazados, list(ARCHIVOS_CSS))
        self.assertEqual(en_disco, sorted(ARCHIVOS_CSS))
        for nombre in ARCHIVOS_CSS:
            self.assertIn(f"css/{nombre}.css", RECURSOS_PRECARGADOS)
        self.assertNotIn("@import", css_completo())

    def test_css_declara_tokens_y_respeta_reduccion_de_movimiento(self):
        css = css_completo()

        self.assertIn("--color-primary", css)
        self.assertIn("--surface", css)
        self.assertIn("--radius-lg", css)
        self.assertIn("--shadow-md", css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)

    def test_css_sube_el_contenido_mientras_hay_un_panel_lateral(self):
        # Sin esta regla el panel «Gestionar» queda tapado por las barras de navegación.
        regla = re.search(
            r"\.app-content:has\(\.offcanvas\.show, \.offcanvas\.showing, "
            r"\.offcanvas\.hiding\) \{[^}]*z-index: (\d+);",
            css_completo(),
        )

        self.assertIsNotNone(regla)
        # Encima de la barra móvil (1040) y debajo de la confirmación (1050).
        self.assertIn(int(regla.group(1)), range(1041, 1050))

    def test_badge_de_version_permanece_en_el_flujo_del_layout(self):
        css = css_completo()
        reglas_version = [
            coincidencia.group("declaraciones")
            for coincidencia in re.finditer(
                r"(?P<selectores>[^{}]+)\{(?P<declaraciones>[^{}]*)\}",
                css,
            )
            if re.search(
                r"(?<![\w-])\.app-version(?![\w-])",
                coincidencia.group("selectores"),
            )
        ]

        self.assertTrue(reglas_version)
        self.assertRegex(
            "\n".join(reglas_version),
            r"(?i)\balign-self\s*:\s*flex-end\b",
        )
        for declaraciones in reglas_version:
            with self.subTest(declaraciones=declaraciones.strip()):
                self.assertNotRegex(
                    declaraciones,
                    r"(?i)\bposition\s*:\s*(?:absolute|fixed|sticky|-webkit-sticky)\b",
                )

        cuerpo = re.search(r"(?m)^body\s*\{(?P<declaraciones>[^}]*)\}", css)
        app_main = re.search(r"(?m)^\.app-main\s*\{(?P<declaraciones>[^}]*)\}", css)
        contenido_publico = re.search(
            r"(?m)^\.public-content\s*\{(?P<declaraciones>[^}]*)\}", css
        )
        self.assertIsNotNone(cuerpo)
        self.assertIsNotNone(app_main)
        self.assertIsNotNone(contenido_publico)
        self.assertRegex(cuerpo.group("declaraciones"), r"\bdisplay\s*:\s*flex\b")
        self.assertRegex(
            cuerpo.group("declaraciones"), r"\bflex-direction\s*:\s*column\b"
        )
        for contenedor in (app_main, contenido_publico):
            self.assertRegex(
                contenedor.group("declaraciones"),
                r"\bflex\s*:\s*1\s+0\s+auto\b",
            )

        inicio_mobile = css.index("@media (max-width: 991.98px)")
        fin_mobile = css.index("@media (max-width: 767.98px)", inicio_mobile)
        css_mobile = css[inicio_mobile:fin_mobile]
        reserva = re.search(
            r"body\.app-authenticated\s*\{[^}]*padding-bottom:\s*"
            r"calc\(\s*(?P<rem>[\d.]+)rem\s*\+\s*"
            r"env\(safe-area-inset-bottom\)\s*\)",
            css_mobile,
        )
        navegacion = re.search(
            r"\.mobile-bottom-nav\s*\{[^}]*height:\s*"
            r"calc\(\s*(?P<rem>[\d.]+)rem\s*\+\s*"
            r"env\(safe-area-inset-bottom\)\s*\)",
            css_mobile,
        )
        self.assertIsNotNone(reserva)
        self.assertIsNotNone(navegacion)
        self.assertGreaterEqual(
            float(reserva.group("rem")),
            float(navegacion.group("rem")),
        )

    def test_paginas_de_error_no_exponen_detalles_tecnicos(self):
        request = RequestFactory().get("/ruta-inexistente/")
        detalle_sensible = "detalle-interno-no-visible"
        respuestas = [
            bad_request(request, Exception(detalle_sensible)),
            permission_denied(request, Exception(detalle_sensible)),
            page_not_found(request, Exception(detalle_sensible)),
            server_error(request),
        ]

        for respuesta, codigo in zip(respuestas, (400, 403, 404, 500), strict=True):
            with self.subTest(codigo=codigo):
                contenido = respuesta.content.decode("utf-8")
                self.assertEqual(respuesta.status_code, codigo)
                self.assertIn(f"ERROR {codigo}", contenido)
                self.assertIn("icons/motoservice-mark-96.png", contenido)
                self.assertIn("icons/favicon-32.png", contenido)
                self.assertNotIn(detalle_sensible, contenido)


class RecursosPropiosTests(TestCase):
    """Bootstrap y HTMX se sirven desde static/vendor, sin CDN de terceros."""

    ARCHIVOS = (
        "vendor/bootstrap/bootstrap.min.css",
        "vendor/bootstrap/bootstrap.bundle.min.js",
        "vendor/htmx/htmx.min.js",
    )

    def test_las_pantallas_no_cargan_recursos_de_terceros(self):
        usuario = get_user_model().objects.create_user(username="mecanico", password="x")
        paginas = {"login": self.client.get(reverse("login"))}
        self.client.force_login(usuario)
        paginas["dashboard"] = self.client.get(reverse("core:dashboard"))

        for nombre, response in paginas.items():
            with self.subTest(pagina=nombre):
                self.assertNotContains(response, "cdn.jsdelivr.net")
                self.assertNotContains(response, "unpkg.com")
                for archivo in self.ARCHIVOS:
                    self.assertContains(response, f"/static/{archivo}")

    def test_los_archivos_existen_y_no_referencian_source_maps(self):
        # ManifestStaticFilesStorage exige el .map que cite un archivo: sin él,
        # collectstatic falla. Al actualizar una librería hay que quitar esa línea.
        for archivo in self.ARCHIVOS:
            with self.subTest(archivo=archivo):
                ruta = settings.BASE_DIR / "static" / archivo
                self.assertTrue(ruta.is_file())
                self.assertNotIn("sourceMappingURL", ruta.read_text(encoding="utf-8"))


class MovimientoTests(SimpleTestCase):
    """Duraciones, movimiento reducido y contrato entre app.js y el CSS."""

    def test_tokens_de_duracion_de_movimiento(self):
        tokens = (settings.BASE_DIR / "static" / "css" / "tokens.css").read_text(encoding="utf-8")

        for nombre, valor in {
            "--dur-press": "140ms",
            "--dur-hover": "200ms",
            "--dur-enter": "240ms",
            "--dur-exit": "160ms",
        }.items():
            with self.subTest(token=nombre):
                self.assertRegex(tokens, rf"{nombre}:\s*{valor}\b")

    def test_css_no_usa_transition_all(self):
        self.assertNotRegex(css_completo(), r"transition:\s*all\b")

    def test_movimiento_reducido_apaga_desplazamientos_y_escalas(self):
        reducido, _ = separar_movimiento_reducido(css_completo())

        self.assertRegex(reducido, r"(?<![\w-])translate:\s*none")
        self.assertRegex(reducido, r"(?<![\w-])scale:\s*none")

    def test_movimiento_reducido_cubre_todos_los_keyframes(self):
        reducido, resto = separar_movimiento_reducido(css_completo())

        keyframes = re.finditer(r"@keyframes\s+([\w-]+)\s*\{", resto)
        for keyframe in keyframes:
            nombre = keyframe.group(1)
            cuerpo, _ = cuerpo_entre_llaves(resto, keyframe.end() - 1)
            if not PROPIEDADES_DE_MOVIMIENTO.search(cuerpo):
                continue
            with self.subTest(keyframes=nombre):
                if nombre in KEYFRAMES_DE_BUCLE:
                    self.assertRegex(
                        reducido,
                        r"animation:\s*none",
                        f"Los bucles ({nombre}) tienen que quedar quietos con movimiento reducido.",
                    )
                    continue
                redefinicion = re.search(rf"@keyframes\s+{re.escape(nombre)}\s*\{{", reducido)
                self.assertIsNotNone(
                    redefinicion,
                    f"@keyframes {nombre} mueve algo y no se redefine con solo opacidad "
                    "dentro de @media (prefers-reduced-motion: reduce).",
                )
                reemplazo, _ = cuerpo_entre_llaves(reducido, redefinicion.end() - 1)
                self.assertIsNone(
                    PROPIEDADES_DE_MOVIMIENTO.search(reemplazo),
                    f"@keyframes {nombre} se redefine en reducido pero sigue moviendo algo.",
                )

    def test_movimiento_reducido_apaga_la_transicion_de_collapsing(self):
        # Sin esto, Bootstrap esperaría un transitionend de la altura que nunca llega.
        reducido, _ = separar_movimiento_reducido(css_completo())

        self.assertRegex(reducido, r"\.collapsing\s*\{[^}]*transition:\s*none\s*!important")

    def test_casillas_de_mantenimientos_se_dibujan_con_css_propio(self):
        pages = (settings.BASE_DIR / "static" / "css" / "pages.css").read_text(encoding="utf-8")

        regla = re.search(r"\.maintenance-checkboxes\s+input\s*\{(?P<declaraciones>[^}]*)\}", pages)

        self.assertIsNotNone(regla)
        # Sin appearance: none, el tilde nativo del navegador queda debajo del SVG animado.
        self.assertRegex(regla.group("declaraciones"), r"(?<![\w-])appearance:\s*none")

    def test_app_js_cuenta_indicadores_solo_la_primera_vez(self):
        app_js = (settings.BASE_DIR / "static" / "js" / "app.js").read_text(encoding="utf-8")

        self.assertIn("sessionStorage", app_js)
        self.assertIn("motoservice:indicadores-contados", app_js)
        # Tras el primer cambio por HTMX las listas nuevas aparecen sin escalonado.
        self.assertIn("htmx:beforeSwap", app_js)
        self.assertIn("sin-escalonado", app_js)


class EstadoVacioConTrazoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_todo_al_dia_dibuja_el_tilde_con_trazo(self):
        aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        aceite.genera_recordatorio = True
        aceite.intervalo_km = 5000
        aceite.save()

        response = self.client.get(reverse("core:dashboard"))

        self.assertContains(response, "Todo al día")
        self.assertContains(response, 'class="empty-state-icon empty-state-icon-trazo"', count=1)
        # «Todavía no hay servicios registrados» sale en la misma página y no lleva trazo.
        self.assertContains(response, "Todavía no hay servicios registrados")
        self.assertContains(response, 'class="empty-state-icon"', count=1)

    def test_otros_estados_vacios_no_llevan_trazo(self):
        TipoMantenimiento.objects.update(genera_recordatorio=False)

        response = self.client.get(reverse("core:dashboard"))

        self.assertContains(response, "Todavía no hay reglas de mantenimiento")
        self.assertNotContains(response, "empty-state-icon-trazo")
