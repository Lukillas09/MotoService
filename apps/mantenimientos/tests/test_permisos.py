from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.mantenimientos.models import TipoMantenimiento
from apps.motos.models import Moto
from apps.usuarios.roles import GRUPO_PROPIETARIO


class ReglasSoloParaElPropietarioTests(TestCase):
    """Crear, editar y desactivar las reglas de mantenimiento es del Propietario."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.usuario = User.objects.create_user(username="operario", password="clave-segura")
        cls.propietario = User.objects.create_user(username="dueno", password="clave-segura")
        cls.propietario.groups.add(Group.objects.create(name=GRUPO_PROPIETARIO))
        cls.superuser = User.objects.create_superuser(
            username="admin", password="clave-segura", email="admin@example.test"
        )
        cls.tipo = TipoMantenimiento.objects.get(nombre="Cambio de aceite")
        cls.cliente = Cliente.objects.create(nombre="Ana", telefono="260 4123456")
        cls.moto = Moto.objects.create(
            cliente=cls.cliente, patente="AF123XY", marca="Honda", modelo="Tornado",
            kilometraje_actual=32000,
        )

    def rutas(self):
        pk = self.tipo.pk
        return (
            ("get", reverse("mantenimientos:configuracion")),
            ("get", reverse("mantenimientos:tipo_create")),
            ("post", reverse("mantenimientos:tipo_create")),
            ("get", reverse("mantenimientos:tipo_update", args=(pk,))),
            ("post", reverse("mantenimientos:tipo_update", args=(pk,))),
            ("post", reverse("mantenimientos:tipo_archive", args=(pk,))),
            ("post", reverse("mantenimientos:tipo_restore", args=(pk,))),
        )

    def activar_una_regla(self):
        self.tipo.genera_recordatorio = True
        self.tipo.intervalo_km = 3000
        self.tipo.save()

    def test_un_usuario_comun_recibe_403_y_no_cambia_nada(self):
        self.client.force_login(self.usuario)
        antes = list(TipoMantenimiento.objects.values_list("pk", "nombre", "activo"))

        for metodo, url in self.rutas():
            with self.subTest(metodo=metodo, url=url):
                response = getattr(self.client, metodo)(
                    url, {"nombre": "Intruso", "genera_recordatorio": ""}
                )
                self.assertEqual(response.status_code, 403)

        self.assertEqual(
            list(TipoMantenimiento.objects.values_list("pk", "nombre", "activo")), antes
        )

    def test_el_propietario_por_grupo_y_el_superusuario_acceden(self):
        for usuario in (self.propietario, self.superuser):
            self.client.force_login(usuario)
            with self.subTest(usuario=usuario.username):
                for nombre in ("configuracion", "tipo_create"):
                    self.assertEqual(
                        self.client.get(reverse(f"mantenimientos:{nombre}")).status_code, 200
                    )
                self.assertEqual(
                    self.client.get(
                        reverse("mantenimientos:tipo_update", args=(self.tipo.pk,))
                    ).status_code,
                    200,
                )

    def test_el_propietario_puede_desactivar_y_restaurar(self):
        self.client.force_login(self.propietario)

        self.client.post(reverse("mantenimientos:tipo_archive", args=(self.tipo.pk,)))
        self.tipo.refresh_from_db()
        self.assertFalse(self.tipo.activo)

        self.client.post(reverse("mantenimientos:tipo_restore", args=(self.tipo.pk,)))
        self.tipo.refresh_from_db()
        self.assertTrue(self.tipo.activo)

    def test_el_usuario_comun_sigue_viendo_las_alertas(self):
        self.client.force_login(self.usuario)

        self.assertEqual(self.client.get(reverse("notificaciones:alertas")).status_code, 200)

    def test_con_reglas_cargadas_los_enlaces_a_la_configuracion_se_ocultan_al_usuario(self):
        self.activar_una_regla()
        configuracion = reverse("mantenimientos:configuracion")
        paginas = (
            reverse("core:dashboard"),
            reverse("notificaciones:alertas"),
            reverse("motos:detail", args=(self.moto.pk,)),
            reverse("servicios:list"),
        )
        self.client.force_login(self.usuario)
        for url in paginas:
            with self.subTest(rol="usuario", url=url):
                self.assertNotContains(self.client.get(url), f'href="{configuracion}"')
        htmx = self.client.get(reverse("notificaciones:alertas"), HTTP_HX_REQUEST="true")
        self.assertNotContains(htmx, f'href="{configuracion}"')

        self.client.force_login(self.propietario)
        for url in (reverse("notificaciones:alertas"), reverse("motos:detail", args=(self.moto.pk,))):
            with self.subTest(rol="propietario", url=url):
                self.assertContains(self.client.get(url), f'href="{configuracion}"')

    def test_sin_reglas_el_usuario_recibe_un_aviso_en_lugar_del_enlace(self):
        # En una base nueva ningún tipo genera recordatorio: es el estado "sin reglas".
        configuracion = reverse("mantenimientos:configuracion")
        self.client.force_login(self.usuario)
        paginas = (
            reverse("core:dashboard"),
            reverse("notificaciones:alertas"),
            reverse("motos:detail", args=(self.moto.pk,)),
        )

        for url in paginas:
            with self.subTest(rol="usuario", url=url):
                response = self.client.get(url)
                self.assertNotContains(response, f'href="{configuracion}"')
                self.assertContains(response, "Pedile al Propietario")

        self.client.force_login(self.propietario)
        for url in paginas:
            with self.subTest(rol="propietario", url=url):
                response = self.client.get(url)
                self.assertContains(response, f'href="{configuracion}"')
                self.assertNotContains(response, "Pedile al Propietario")

    def test_el_menu_de_mantenimientos_solo_ofrece_la_configuracion_al_propietario(self):
        configuracion = reverse("mantenimientos:configuracion")
        self.client.force_login(self.usuario)
        alertas = self.client.get(reverse("notificaciones:alertas"))
        self.assertNotContains(alertas, "Secciones de mantenimiento")

        self.client.force_login(self.propietario)
        alertas = self.client.get(reverse("notificaciones:alertas"))
        self.assertContains(alertas, "Secciones de mantenimiento")
        self.assertContains(alertas, f'href="{configuracion}"')

    def test_la_guia_no_manda_al_usuario_a_una_pantalla_que_no_puede_abrir(self):
        configuracion = reverse("mantenimientos:configuracion")
        url = reverse("core:guia_tema", args=["mantenimientos"])

        self.client.force_login(self.usuario)
        guia = self.client.get(url)
        self.assertEqual(guia.status_code, 200)
        self.assertNotContains(guia, f'href="{configuracion}"')
        self.assertNotContains(guia, "guide-step")
        self.assertContains(guia, "Solo el Propietario")
        self.assertContains(guia, 'id="reglas"')

        self.client.force_login(self.propietario)
        guia = self.client.get(url)
        self.assertContains(guia, f'href="{configuracion}"')
        self.assertContains(guia, "guide-step")
        self.assertNotContains(guia, "Solo el Propietario")
        self.assertContains(guia, 'id="reglas"')
