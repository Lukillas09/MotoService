from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import Client as TestClient
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.mantenimientos.services import EstadoMantenimiento
from apps.motos.forms import MotoForm
from apps.motos.models import Moto
from apps.notificaciones.services import marcar_no_interesado
from apps.servicios.models import Servicio


def mensaje_de_whatsapp(url):
    return parse_qs(urlsplit(url).query)["text"][0].casefold()


class MotoViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.cliente = Cliente.objects.create(
            nombre="Carlos", apellido="González", telefono="260 4123456"
        )
        cls.cliente_archivado = Cliente.objects.create(
            nombre="Martín", apellido="Pérez", activo=False
        )
        cls.moto = Moto.objects.create(
            cliente=cls.cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado XR250",
            anio=2021,
            cilindrada_cc=250,
            kilometraje_actual=32450,
        )
        cls.moto_archivada = Moto.objects.create(
            cliente=cls.cliente,
            patente="AG456TR",
            marca="Yamaha",
            modelo="FZ",
            activo=False,
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def datos_moto(self, **cambios):
        datos = {
            "cliente": self.cliente.pk,
            "patente": "AE987ZX",
            "marca": "Yamaha",
            "modelo": "MT-03",
            "anio": 2022,
            "cilindrada_cc": 321,
            "color": "Negro",
            "kilometraje_actual": 12000,
            "numero_chasis": "CHASIS-1",
            "numero_motor": "MOTOR-1",
            "observaciones": "Sin novedades",
        }
        datos.update(cambios)
        return datos

    def test_todas_las_vistas_requieren_login(self):
        cliente_anonimo = TestClient()
        solicitudes = (
            ("get", reverse("motos:list")),
            ("get", reverse("motos:create")),
            ("get", reverse("motos:detail", args=(self.moto.pk,))),
            ("get", reverse("motos:update", args=(self.moto.pk,))),
            ("post", reverse("motos:archive", args=(self.moto.pk,))),
            ("post", reverse("motos:restore", args=(self.moto_archivada.pk,))),
        )

        for metodo, url in solicitudes:
            with self.subTest(url=url):
                response = getattr(cliente_anonimo, metodo)(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))

    def test_listado_muestra_activas_y_propietario(self):
        response = self.client.get(reverse("motos:list"))

        self.assertContains(response, "AF123XY")
        self.assertContains(response, "Carlos González")
        self.assertContains(response, "32.450 km")
        self.assertNotContains(response, "AG456TR")

    def test_listado_encabezado_no_usa_boton_grande(self):
        response = self.client.get(reverse("motos:list"))

        self.assertContains(
            response, f'<a class="btn btn-primary" href="{reverse("motos:create")}">'
        )
        self.assertNotContains(response, "btn-lg")

    def test_listado_enlaza_toda_la_tarjeta_a_la_ficha_sin_botones_repetidos(self):
        response = self.client.get(reverse("motos:list"))

        self.assertContains(
            response,
            f'<a class="stretched-link moto-card-link" href="{reverse("motos:detail", args=(self.moto.pk,))}">',
        )
        self.assertNotContains(response, "Ver moto")
        self.assertNotContains(
            response, f'href="{reverse("motos:update", args=(self.moto.pk,))}"'
        )
        self.assertNotContains(response, 'class="moto-card-actions"')

    def test_listado_de_archivadas(self):
        response = self.client.get(reverse("motos:list"), {"estado": "archivadas"})

        self.assertContains(response, "AG456TR")
        self.assertNotContains(response, "AF123XY")
        self.assertContains(response, "Restaurar")

    def test_busqueda_por_patente_modelo_y_cliente(self):
        consultas = ("af-123 xy", "Tornado", "González", "2604")

        for termino in consultas:
            with self.subTest(termino=termino):
                response = self.client.get(reverse("motos:list"), {"q": termino})
                self.assertContains(response, "AF123XY")

    def test_busqueda_htmx_devuelve_solo_el_parcial(self):
        response = self.client.get(
            reverse("motos:list"),
            {"q": "Tornado"},
            HTTP_HX_REQUEST="true",
        )

        self.assertTemplateUsed(response, "motos/partials/lista.html")
        self.assertNotContains(response, "<!doctype html>")

    def test_formulario_preselecciona_cliente_desde_querystring(self):
        response = self.client.get(
            reverse("motos:create"), {"cliente": self.cliente.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].initial["cliente"], self.cliente)

    def test_cliente_inicial_invalido_devuelve_404(self):
        response = self.client.get(reverse("motos:create"), {"cliente": "abc"})

        self.assertEqual(response.status_code, 404)

    def test_crear_moto_normaliza_patente_y_redirige_al_detalle(self):
        response = self.client.post(
            reverse("motos:create"),
            self.datos_moto(patente="ae-987 zx"),
            follow=True,
        )

        moto = Moto.objects.get(patente="AE987ZX")
        self.assertEqual(moto.kilometraje_actual, 12000)
        self.assertRedirects(response, reverse("motos:detail", args=(moto.pk,)))
        self.assertContains(response, "Moto creada correctamente.")

    def test_crear_moto_rechaza_patente_duplicada(self):
        response = self.client.post(
            reverse("motos:create"), self.datos_moto(patente="af-123-xy")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("patente", response.context["form"].errors)

    def test_no_permite_asignar_nueva_moto_a_cliente_archivado(self):
        response = self.client.post(
            reverse("motos:create"),
            self.datos_moto(cliente=self.cliente_archivado.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("cliente", response.context["form"].errors)

    def test_revalida_cliente_activo_justo_antes_de_crear_moto(self):
        validar = MotoForm.is_valid

        def validar_y_archivar(form):
            es_valido = validar(form)
            if es_valido:
                Cliente.objects.filter(pk=self.cliente.pk).update(activo=False)
            return es_valido

        with patch.object(MotoForm, "is_valid", validar_y_archivar):
            response = self.client.post(
                reverse("motos:create"),
                self.datos_moto(patente="AC123DE"),
            )

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"],
            "cliente",
            "Restaurá el cliente antes de registrar una moto nueva.",
        )
        self.assertFalse(Moto.objects.filter(patente="AC123DE").exists())

    def test_detalle_muestra_datos_e_historial_vacio(self):
        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(response, "Honda Tornado XR250")
        self.assertContains(response, "250 cc")
        self.assertContains(response, "32.450 km")
        self.assertContains(response, "Todavía no hay servicios registrados.")

    def test_detalle_no_repite_la_patente_en_la_grilla_de_datos(self):
        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(response, "AF123XY")
        self.assertNotContains(response, "<span>Patente</span>")
        self.assertContains(response, "<span>Año</span>")
        self.assertContains(response, "<span>Kilometraje</span>")
        self.assertContains(response, "detail-stat-grid detail-stat-grid-dos")

    def test_detalle_no_muestra_badge_activa_y_si_archivada(self):
        activa = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))
        archivada = self.client.get(
            reverse("motos:detail", args=(self.moto_archivada.pk,))
        )

        self.assertNotContains(activa, 'status-success">Activa</span>')
        self.assertNotContains(activa, 'status-neutral">Archivada</span>')
        self.assertContains(archivada, 'status-neutral">Archivada</span>')
        self.assertContains(archivada, "Restaurar moto")

    def test_detalle_archivar_es_un_enlace_discreto_que_conserva_la_confirmacion(self):
        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(
            response,
            f'action="{reverse("motos:archive", args=(self.moto.pk,))}"',
        )
        self.assertContains(response, 'method="post"')
        self.assertContains(response, 'data-confirm-tone="danger"')
        self.assertContains(response, 'class="btn btn-link btn-archivar" type="submit"')

    def test_detalle_sin_datos_opcionales_invita_a_completarlos(self):
        moto = Moto.objects.create(
            cliente=self.cliente, patente="AB111CD", marca="Zanella", modelo="ZB"
        )

        response = self.client.get(reverse("motos:detail", args=(moto.pk,)))

        self.assertContains(
            response,
            "Todavía no cargaste cilindrada, color, chasis, motor ni observaciones.",
        )
        self.assertContains(response, "Completar datos")
        self.assertContains(
            response, f'href="{reverse("motos:update", args=(moto.pk,))}"'
        )
        self.assertNotContains(response, "<dt>Cilindrada</dt>")

    def test_detalle_muestra_solo_los_datos_cargados(self):
        moto = Moto.objects.create(
            cliente=self.cliente,
            patente="AB222CD",
            marca="Zanella",
            modelo="ZB",
            color="Rojo",
        )

        response = self.client.get(reverse("motos:detail", args=(moto.pk,)))

        self.assertContains(response, "<dt>Color</dt><dd>Rojo</dd>")
        self.assertContains(response, "Rojo</span>")
        self.assertNotContains(response, "· Rojo")
        self.assertNotContains(response, "<dt>Número de chasis</dt>")
        self.assertNotContains(response, "Todavía no cargaste")
        self.assertContains(response, "Completar datos")

    def test_detalle_con_todos_los_datos_no_ofrece_completarlos(self):
        moto = Moto.objects.create(
            cliente=self.cliente,
            patente="AB333CD",
            marca="Zanella",
            modelo="ZB",
            cilindrada_cc=110,
            color="Azul",
            numero_chasis="CH-1",
            numero_motor="MO-1",
            observaciones="Sin novedades",
        )

        response = self.client.get(reverse("motos:detail", args=(moto.pk,)))

        self.assertContains(response, "· Azul")
        self.assertContains(response, "<dt>Observaciones</dt>")
        self.assertNotContains(response, "Completar datos")

    def test_historial_muestra_badge_solo_si_el_servicio_no_esta_finalizado(self):
        Servicio.objects.create(
            moto=self.moto,
            fecha=timezone.localdate(),
            estado=Servicio.Estado.FINALIZADO,
        )
        Servicio.objects.create(
            moto=self.moto,
            fecha=timezone.localdate(),
            estado=Servicio.Estado.ABIERTO,
        )

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertNotContains(response, ">Finalizado</span>")
        self.assertContains(response, ">Abierto</span>")

    def test_historial_enlaza_cada_visita_al_servicio_sin_boton_ver_detalle(self):
        servicio = Servicio.objects.create(
            moto=self.moto,
            fecha=timezone.localdate(),
            trabajos_adicionales="Cambio de cadena",
            kilometraje=28500,
        )

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        detalle = reverse("servicios:detail", args=(servicio.pk,))
        self.assertContains(
            response,
            f'<a class="stretched-link service-history-link" href="{detalle}">Otro: Cambio de cadena</a>',
            count=1,
        )
        self.assertNotContains(response, "Ver detalle")
        self.assertContains(response, "28.500 km")

    def test_historial_sin_kilometraje_dice_km_sin_registrar(self):
        Servicio.objects.create(moto=self.moto, fecha=timezone.localdate())

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(response, "Km sin registrar")
        self.assertContains(response, 'class="service-history-sin-precio"')

    def test_encabezados_de_seccion_no_llevan_cuadrado_de_icono(self):
        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(response, 'id="datos-moto"')
        self.assertContains(response, 'id="estado-mantenimientos"')
        self.assertContains(response, 'id="historial-moto"')
        self.assertNotContains(response, "section-icon")

    def test_historial_acorta_el_boton_nuevo_servicio_en_celular(self):
        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertContains(response, "text-nowrap")
        self.assertContains(response, '<span class="d-none d-sm-inline">Nuevo servicio</span>')
        self.assertContains(response, '<span class="d-sm-none">Servicio</span>')

    def test_detalle_muestra_estados_de_todas_las_reglas_activas(self):
        aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        aceite.genera_recordatorio = True
        aceite.intervalo_km = 3000
        aceite.aviso_km = 1000
        aceite.save()
        filtro = TipoMantenimiento.objects.get(nombre="Filtro de aire")
        filtro.genera_recordatorio = True
        filtro.intervalo_meses = 12
        filtro.save()
        servicio = Servicio.objects.create(
            moto=self.moto,
            fecha=timezone.localdate(),
            kilometraje=30000,
        )
        MantenimientoRealizado.objects.create(
            servicio=servicio,
            tipo_mantenimiento=aceite,
        )

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        estados = {
            estado.tipo_mantenimiento.nombre: estado.estado
            for estado in response.context["estados_mantenimiento"]
        }
        self.assertEqual(estados["Cambio de aceite"], EstadoMantenimiento.PROXIMO)
        self.assertEqual(estados["Filtro de aire"], EstadoMantenimiento.SIN_REGISTRO)
        self.assertContains(response, "Estado de mantenimientos")
        self.assertContains(response, 'class="maintenance-state-head" aria-hidden="true"')
        self.assertContains(response, "alert-cell-label maintenance-state-label")
        self.assertContains(response, "33.000 km")
        self.assertContains(response, "Sin registro")
        self.assertContains(response, "https://wa.me/")

    def test_detalle_omite_recordatorios_desactivados(self):
        aceite = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        aceite.intervalo_meses = 12
        aceite.genera_recordatorio = False
        aceite.save()

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertEqual(response.context["estados_mantenimiento"], ())
        self.assertContains(response, "No hay reglas de mantenimiento activas.")

    def crear_dos_alertas_vencidas(self):
        """Cadena y aceite vencidos por km (en ese orden alfabético) para self.moto."""
        reglas = []
        for nombre in ("Cadena / transmisión", "Cambio de aceite"):
            tipo = TipoMantenimiento.objects.get(nombre=nombre)
            tipo.genera_recordatorio = True
            tipo.intervalo_km = 3000
            tipo.aviso_km = 0
            tipo.save()
            reglas.append(tipo)
        servicio = Servicio.objects.create(
            moto=self.moto, fecha=timezone.localdate(), kilometraje=20000
        )
        return [
            (
                tipo,
                MantenimientoRealizado.objects.create(
                    servicio=servicio, tipo_mantenimiento=tipo
                ),
            )
            for tipo in reglas
        ]

    def rechazar(self, tipo, base):
        marcar_no_interesado(
            moto_id=self.moto.pk,
            tipo_id=tipo.pk,
            mantenimiento_base_esperado_id=base.pk,
            usuario=self.usuario,
        )

    def test_whatsapp_de_la_ficha_usa_la_primera_alerta_accionable(self):
        self.crear_dos_alertas_vencidas()

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        mensaje = mensaje_de_whatsapp(response.context["whatsapp_url"])
        self.assertIn("cadena / transmisión", mensaje)
        self.assertContains(response, "https://wa.me/")

    def test_whatsapp_de_la_ficha_no_ofrece_un_mantenimiento_rechazado(self):
        (cadena, base_cadena), (aceite, _base_aceite) = self.crear_dos_alertas_vencidas()
        self.rechazar(cadena, base_cadena)

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        mensaje = mensaje_de_whatsapp(response.context["whatsapp_url"])
        self.assertIn("cambio de aceite", mensaje)
        self.assertNotIn("cadena", mensaje)

    def test_whatsapp_de_la_ficha_se_oculta_sin_alertas_accionables(self):
        for tipo, base in self.crear_dos_alertas_vencidas():
            self.rechazar(tipo, base)

        response = self.client.get(reverse("motos:detail", args=(self.moto.pk,)))

        self.assertIsNone(response.context["whatsapp_url"])
        self.assertNotContains(response, "https://wa.me/")

    def test_editar_moto_vuelve_a_normalizar_patente(self):
        response = self.client.post(
            reverse("motos:update", args=(self.moto.pk,)),
            self.datos_moto(
                patente=" zz-999 aa ",
                kilometraje_actual=self.moto.kilometraje_actual,
            ),
            follow=True,
        )

        self.moto.refresh_from_db()
        self.assertEqual(self.moto.patente, "ZZ999AA")
        self.assertContains(response, "Moto actualizada correctamente.")

    def test_editar_moto_rechaza_kilometraje_menor_y_conserva_el_real(self):
        moto = Moto.objects.create(
            cliente=self.cliente,
            marca="Honda",
            modelo="Wave",
            kilometraje_actual=12000,
        )

        response = self.client.post(
            reverse("motos:update", args=(moto.pk,)),
            self.datos_moto(patente="AB123CD", kilometraje_actual=9000),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("kilometraje_actual", response.context["form"].errors)
        self.assertContains(
            response,
            "El kilometraje no puede ser menor al último registrado (12.000 km).",
        )
        moto.refresh_from_db()
        self.assertEqual(moto.kilometraje_actual, 12000)

    def test_editar_moto_permite_kilometraje_igual(self):
        response = self.client.post(
            reverse("motos:update", args=(self.moto.pk,)),
            self.datos_moto(kilometraje_actual=32450),
            follow=True,
        )

        self.moto.refresh_from_db()
        self.assertEqual(self.moto.kilometraje_actual, 32450)
        self.assertContains(response, "Moto actualizada correctamente.")

    def test_editar_moto_permite_aumentar_kilometraje(self):
        response = self.client.post(
            reverse("motos:update", args=(self.moto.pk,)),
            self.datos_moto(kilometraje_actual=33000),
            follow=True,
        )

        self.moto.refresh_from_db()
        self.assertEqual(self.moto.kilometraje_actual, 33000)
        self.assertContains(response, "Moto actualizada correctamente.")

    def test_edicion_conserva_cliente_archivado_actual_como_opcion(self):
        Cliente.objects.filter(pk=self.cliente_archivado.pk).update(activo=True)
        moto = Moto.objects.create(
            cliente=self.cliente_archivado, marca="Honda", modelo="Biz"
        )
        Cliente.objects.filter(pk=self.cliente_archivado.pk).update(activo=False)
        self.cliente_archivado.refresh_from_db()

        response = self.client.get(reverse("motos:update", args=(moto.pk,)))

        self.assertIn(self.cliente_archivado, response.context["form"].fields["cliente"].queryset)

    def test_archivar_y_restaurar_son_post(self):
        archive_url = reverse("motos:archive", args=(self.moto.pk,))
        restore_url = reverse("motos:restore", args=(self.moto.pk,))

        self.assertEqual(self.client.get(archive_url).status_code, 405)
        archive_response = self.client.post(archive_url, follow=True)
        self.moto.refresh_from_db()
        self.assertFalse(self.moto.activo)
        self.assertContains(archive_response, "Moto archivada.")

        self.assertEqual(self.client.get(restore_url).status_code, 405)
        restore_response = self.client.post(restore_url, follow=True)
        self.moto.refresh_from_db()
        self.assertTrue(self.moto.activo)
        self.assertContains(restore_response, "Moto restaurada.")

    def test_id_inexistente_devuelve_404(self):
        response = self.client.get(reverse("motos:detail", args=(999999,)))

        self.assertEqual(response.status_code, 404)
