from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.clientes.models import Cliente
from apps.motos.models import Moto
from apps.servicios.models import Servicio


class RestriccionesDeLaBaseTests(TestCase):
    """La base rechaza lo que la validación de los modelos ya rechaza.

    bulk_create y update() no pasan por save()/full_clean(): sin estas
    restricciones un dato inválido entraría igual.
    """

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Cliente.objects.create(nombre="Carlos")
        cls.moto = Moto.objects.create(cliente=cls.cliente, marca="Honda", modelo="Wave")
        cls.servicio = Servicio.objects.create(moto=cls.moto)

    def assertRechazada(self, operacion):
        with self.assertRaises(IntegrityError), transaction.atomic():
            operacion()

    def test_cliente_sin_nombre(self):
        self.assertRechazada(lambda: Cliente.objects.bulk_create([Cliente(nombre="")]))
        self.assertRechazada(
            lambda: Cliente.objects.filter(pk=self.cliente.pk).update(nombre="")
        )

    def test_moto_sin_marca_o_sin_modelo(self):
        self.assertRechazada(
            lambda: Moto.objects.bulk_create(
                [Moto(cliente=self.cliente, marca="", modelo="Wave")]
            )
        )
        self.assertRechazada(
            lambda: Moto.objects.bulk_create(
                [Moto(cliente=self.cliente, marca="Honda", modelo="")]
            )
        )
        self.assertRechazada(
            lambda: Moto.objects.filter(pk=self.moto.pk).update(marca="")
        )
        self.assertRechazada(
            lambda: Moto.objects.filter(pk=self.moto.pk).update(modelo="")
        )

    def test_servicio_con_estado_desconocido(self):
        self.assertRechazada(
            lambda: Servicio.objects.filter(pk=self.servicio.pk).update(estado="BORRADOR")
        )
        self.assertRechazada(
            lambda: Servicio.objects.bulk_create(
                [
                    Servicio(
                        moto=self.moto,
                        cliente=self.cliente,
                        estado="",
                    )
                ]
            )
        )

    def test_los_estados_validos_siguen_permitidos(self):
        for estado in Servicio.Estado.values:
            with self.subTest(estado=estado):
                Servicio.objects.filter(pk=self.servicio.pk).update(estado=estado)
        Cliente.objects.filter(pk=self.cliente.pk).update(nombre="Carlos Gómez")
        Moto.objects.filter(pk=self.moto.pk).update(marca="Yamaha", modelo="FZ")
