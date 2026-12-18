from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.mantenimientos.models import MantenimientoRealizado, TipoMantenimiento
from apps.motos.models import Moto
from apps.servicios.models import Servicio


ESTADOS = ("pendiente", "contactado", "pospuesto", "turno", "no_interesado")


class FiltroSeguimientoTests(TestCase):
    """Una moto con cinco alertas, cada una en un estado de seguimiento distinto."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cliente = Cliente.objects.create(
            nombre="Carlos", apellido="González", telefono="261 555-1000"
        )
        cls.moto = Moto.objects.create(
            cliente=cliente,
            patente="AF123XY",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=20000,
        )
        cls.tipos = {}
        cls.bases = {}
        for estado in ESTADOS:
            tipo = TipoMantenimiento.objects.create(
                nombre=f"Control {estado}",
                genera_recordatorio=True,
                intervalo_km=5000,
                aviso_km=500,
            )
            servicio = Servicio.objects.create(
                moto=cls.moto,
                fecha=timezone.localdate() - timedelta(days=365),
                kilometraje=10000,
            )
            cls.tipos[estado] = tipo
            cls.bases[estado] = MantenimientoRealizado.objects.create(
                servicio=servicio, tipo_mantenimiento=tipo
            )

    def setUp(self):
        self.client.force_login(self.usuario)
        manana = timezone.localtime() + timedelta(days=2)
        self.accion("contactar", "contactado")
        self.accion("posponer", "pospuesto", plazo="7")
        self.accion("turno", "turno", turno_para=manana.strftime("%Y-%m-%dT%H:%M"))
        self.accion("no_interesado", "no_interesado")

    def accion(self, vista, estado, **datos):
        respuesta = self.client.post(
            reverse(
                f"notificaciones:{vista}",
                args=(self.moto.pk, self.tipos[estado].pk),
            ),
            {"mantenimiento_base": self.bases[estado].pk, **datos},
        )
        self.assertEqual(respuesta.status_code, 302)

    def nombres(self, **filtros):
        respuesta = self.client.get(reverse("notificaciones:alertas"), filtros)
        self.assertEqual(respuesta.status_code, 200)
        return {
            alerta.tipo_mantenimiento.nombre.removeprefix("Control ")
            for alerta in respuesta.context["alertas"]
        }

    def test_cada_filtro_muestra_solo_las_alertas_de_su_estado(self):
        esperado = {
            "": {"pendiente", "contactado"},
            "accionables": {"pendiente", "contactado"},
            "contactados": {"contactado"},
            "pospuestos": {"pospuesto"},
            "turnos": {"turno"},
            "no_interesados": {"no_interesado"},
            "todos": set(ESTADOS),
        }
        for filtro, nombres in esperado.items():
            with self.subTest(seguimiento=filtro):
                datos = {"seguimiento": filtro} if filtro else {}
                self.assertEqual(self.nombres(**datos), nombres)

    def test_un_seguimiento_invalido_no_aplica_ningun_filtro(self):
        # Con el formulario inválido el listado muestra todo, sin filtrar nada.
        for valor in ("inexistente", ""):
            with self.subTest(seguimiento=valor):
                self.assertEqual(
                    self.nombres(seguimiento=valor, tipo=str(self.tipos["turno"].pk)),
                    set(ESTADOS),
                )

    def test_el_filtro_de_seguimiento_respeta_los_otros_filtros(self):
        tipo = self.tipos["pospuesto"]

        self.assertEqual(
            self.nombres(seguimiento="pospuestos", tipo=str(tipo.pk)), {"pospuesto"}
        )
        self.assertEqual(
            self.nombres(
                seguimiento="pospuestos", tipo=str(self.tipos["turno"].pk)
            ),
            set(),
        )
        self.assertEqual(
            self.nombres(seguimiento="todos", tipo=str(tipo.pk)), {"pospuesto"}
        )
        self.assertEqual(self.nombres(seguimiento="todos", q="Control turno"), {"turno"})
        self.assertEqual(self.nombres(seguimiento="pospuestos", q="Control turno"), set())

    def test_buscar_con_estado_y_seguimiento_juntos_filtra_igual_que_antes(self):
        # El formulario manda q, tipo, estado y seguimiento en la misma consulta: la píldora
        # elegida arriba (campos ocultos) se conserva al buscar.
        self.assertEqual(
            self.nombres(estado="VENCIDO", seguimiento="todos", q="Control turno", tipo=""),
            {"turno"},
        )
        self.assertEqual(
            self.nombres(estado="PROXIMO", seguimiento="todos", q="Control turno", tipo=""),
            set(),
        )
        self.assertEqual(
            self.nombres(estado="", seguimiento="pospuestos", q="Control", tipo=""),
            {"pospuesto"},
        )
