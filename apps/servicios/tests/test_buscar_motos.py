from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client as TestClient
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.motos.models import Moto
from apps.servicios.services import buscar_motos_para_servicio

en_postgresql = skipUnless(
    connection.vendor == "postgresql",
    "unaccent es una extensión de PostgreSQL; en SQLite la búsqueda distingue tildes.",
)


def motos_de(resultado):
    return [moto for grupo in resultado["grupos"] for moto in grupo["motos"]]


class BuscarMotosParaServicioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.juan = Cliente.objects.create(
            nombre="Juan", apellido="Perez", telefono="260 4111111"
        )
        cls.tornado = Moto.objects.create(
            cliente=cls.juan,
            patente="A223ZDU",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=12000,
        )
        cls.yamaha = Moto.objects.create(
            cliente=cls.juan, patente="B456CDE", marca="Yamaha", modelo="FZ"
        )
        cls.suzuki = Moto.objects.create(
            cliente=cls.juan, patente="C789FGH", marca="Suzuki", modelo="GN"
        )
        cls.moto_archivada = Moto.objects.create(
            cliente=cls.juan,
            patente="D111EEE",
            marca="Kawasaki",
            modelo="Ninja",
            activo=False,
        )
        cls.cliente_archivado = Cliente.objects.create(nombre="Pedro", apellido="Lopez")
        cls.moto_de_archivado = Moto.objects.create(
            cliente=cls.cliente_archivado,
            patente="E222FFF",
            marca="Zanella",
            modelo="ZB",
        )
        cls.cliente_archivado.activo = False
        cls.cliente_archivado.save()
        cls.ana = Cliente.objects.create(nombre="Ana", apellido="Perez")
        cls.maria = Cliente.objects.create(nombre="Maria", apellido="Gomez")
        cls.moto_maria = Moto.objects.create(
            cliente=cls.maria, patente="F333GGG", marca="Motomel", modelo="Skua"
        )

    def crear_moto(self, cliente, patente, marca="Honda", modelo="Wave"):
        return Moto.objects.create(
            cliente=cliente, patente=patente, marca=marca, modelo=modelo
        )

    def test_la_patente_se_encuentra_con_cualquier_formato(self):
        for termino in ("a223", "A 223-ZDU", "a223zdu", "A223-ZDU"):
            with self.subTest(termino=termino):
                resultado = buscar_motos_para_servicio(termino)
                self.assertEqual(motos_de(resultado), [self.tornado])

    def test_encuentra_por_nombre_apellido_marca_modelo_y_telefono(self):
        tres_de_juan = [self.tornado, self.yamaha, self.suzuki]
        casos = (
            ("juan", tres_de_juan),
            ("perez", tres_de_juan),
            ("juan perez", tres_de_juan),
            ("tornado", [self.tornado]),
            ("honda", [self.tornado]),
            ("2604111", tres_de_juan),
        )
        for termino, esperadas in casos:
            with self.subTest(termino=termino):
                resultado = buscar_motos_para_servicio(termino)
                self.assertCountEqual(motos_de(resultado), esperadas)

    def test_la_tilde_exacta_encuentra_en_cualquier_base(self):
        zoe = Cliente.objects.create(nombre="Zoe", apellido="Pérez")
        moto = self.crear_moto(zoe, "H555JJJ")

        resultado = buscar_motos_para_servicio("Pérez")

        self.assertIn(moto, motos_de(resultado))

    @en_postgresql
    def test_un_cliente_con_tilde_se_encuentra_sin_escribirla(self):
        zoe = Cliente.objects.create(nombre="Zoe", apellido="Pérez")
        moto = self.crear_moto(zoe, "H555JJJ")

        resultado = buscar_motos_para_servicio("perez")

        self.assertIn(moto, motos_de(resultado))

    def test_un_cliente_con_tres_motos_devuelve_un_solo_grupo(self):
        resultado = buscar_motos_para_servicio("juan")

        self.assertEqual(len(resultado["grupos"]), 1)
        self.assertEqual(resultado["grupos"][0]["cliente"], self.juan)
        self.assertCountEqual(
            resultado["grupos"][0]["motos"], [self.tornado, self.yamaha, self.suzuki]
        )
        self.assertEqual(resultado["total"], 3)

    def test_dos_clientes_forman_dos_grupos_ordenados_por_apellido_y_nombre(self):
        carlos = Cliente.objects.create(nombre="Carlos", apellido="Perez")
        moto_carlos = self.crear_moto(carlos, "G444HHH")

        resultado = buscar_motos_para_servicio("perez")

        self.assertEqual([g["cliente"] for g in resultado["grupos"]], [carlos, self.juan])
        self.assertEqual(resultado["grupos"][0]["motos"], [moto_carlos])

    def test_excluye_la_moto_archivada_y_la_del_cliente_archivado(self):
        for termino in ("kawasaki", "D111EEE", "zanella", "lopez", "E222FFF"):
            with self.subTest(termino=termino):
                resultado = buscar_motos_para_servicio(termino)
                self.assertEqual(resultado["grupos"], [])
                self.assertEqual(resultado["clientes_sin_motos"], [])

    def test_cliente_sin_motos_activas_se_ofrece_para_agregarle_una(self):
        resultado = buscar_motos_para_servicio("ana perez")

        self.assertEqual(resultado["grupos"], [])
        self.assertEqual(resultado["clientes_sin_motos"], [self.ana])

    def test_cliente_con_solo_motos_archivadas_cuenta_como_sin_motos(self):
        nora = Cliente.objects.create(nombre="Nora", apellido="Diaz")
        Moto.objects.create(
            cliente=nora, marca="Honda", modelo="CG", activo=False
        )

        resultado = buscar_motos_para_servicio("nora")

        self.assertEqual(resultado["clientes_sin_motos"], [nora])

    def test_cliente_con_motos_no_aparece_como_sin_motos(self):
        resultado = buscar_motos_para_servicio("perez")

        self.assertEqual(resultado["clientes_sin_motos"], [self.ana])

    def test_termino_corto_o_vacio_devuelve_none_sin_consultar(self):
        for termino in (None, "", "   ", "a", " a "):
            with self.subTest(termino=termino):
                with self.assertNumQueries(0):
                    self.assertIsNone(buscar_motos_para_servicio(termino))

    def test_tope_de_resultados_avisa_que_hay_mas(self):
        cliente = Cliente.objects.create(nombre="Lucia", apellido="Torres")
        for i in range(10):
            self.crear_moto(cliente, f"TOP{i:03d}XY", marca="Gilera")

        resultado = buscar_motos_para_servicio("gilera")

        self.assertEqual(len(motos_de(resultado)), 8)
        self.assertEqual(resultado["total"], 8)
        self.assertTrue(resultado["hay_mas"])

    def test_con_exactamente_el_tope_no_avisa_que_hay_mas(self):
        cliente = Cliente.objects.create(nombre="Lucia", apellido="Torres")
        for i in range(8):
            self.crear_moto(cliente, f"TOP{i:03d}XY", marca="Gilera")

        resultado = buscar_motos_para_servicio("gilera")

        self.assertEqual(len(motos_de(resultado)), 8)
        self.assertFalse(resultado["hay_mas"])

    def test_la_patente_va_antes_que_el_nombre_y_el_resto_por_apellido_y_nombre(self):
        hugo = Cliente.objects.create(nombre="Hugo", apellido="Garcia")
        alberto = Cliente.objects.create(nombre="Alberto", apellido="Garcia")
        alicia = Cliente.objects.create(nombre="Alicia", apellido="Garrido")
        zacarias = Cliente.objects.create(nombre="Zacarias", apellido="Zapata")
        moto_hugo = self.crear_moto(hugo, "XYZ123")
        moto_alberto = self.crear_moto(alberto, "J666KKK")
        moto_alicia = self.crear_moto(alicia, "L777MMM")
        moto_zacarias = self.crear_moto(zacarias, "GAR456")

        resultado = buscar_motos_para_servicio("gar")

        self.assertEqual(
            motos_de(resultado),
            [moto_zacarias, moto_alberto, moto_hugo, moto_alicia],
        )

    def test_las_motos_no_contiguas_de_un_cliente_quedan_en_un_solo_grupo(self):
        hugo = Cliente.objects.create(nombre="Hugo", apellido="Garcia")
        alberto = Cliente.objects.create(nombre="Alberto", apellido="Garcia")
        por_patente = self.crear_moto(hugo, "GAR111")
        por_nombre = self.crear_moto(hugo, "XYZ123")
        de_alberto = self.crear_moto(alberto, "J666KKK")

        resultado = buscar_motos_para_servicio("gar")

        self.assertEqual(
            [(g["cliente"], g["motos"]) for g in resultado["grupos"]],
            [(hugo, [por_patente, por_nombre]), (alberto, [de_alberto])],
        )

    def test_dos_clientes_con_el_mismo_nombre_no_se_mezclan(self):
        otro_juan = Cliente.objects.create(nombre="Juan", apellido="Perez")
        moto = self.crear_moto(otro_juan, "N888PPP")

        resultado = buscar_motos_para_servicio("juan perez")

        self.assertEqual(len(resultado["grupos"]), 2)
        self.assertEqual(
            {g["cliente"].pk: len(g["motos"]) for g in resultado["grupos"]},
            {self.juan.pk: 3, otro_juan.pk: 1},
        )
        self.assertIn(moto, motos_de(resultado))

    def test_hace_dos_consultas_sin_n_mas_uno(self):
        with self.assertNumQueries(2):
            resultado = buscar_motos_para_servicio("perez")
            for grupo in resultado["grupos"]:
                grupo["cliente"].nombre_completo
                for moto in grupo["motos"]:
                    moto.cliente.nombre_completo

    def test_recorta_el_termino_a_cien_caracteres(self):
        resultado = buscar_motos_para_servicio("juan " * 1000)

        self.assertLessEqual(len(resultado["termino"]), 100)


class BuscarMotosVistaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="mecanico", password="clave-segura"
        )
        cls.juan = Cliente.objects.create(
            nombre="Juan", apellido="Perez", telefono="260 4111111"
        )
        cls.tornado = Moto.objects.create(
            cliente=cls.juan,
            patente="A223ZDU",
            marca="Honda",
            modelo="Tornado",
            kilometraje_actual=12000,
        )
        cls.yamaha = Moto.objects.create(
            cliente=cls.juan, patente="B456CDE", marca="Yamaha", modelo="FZ"
        )
        cls.ana = Cliente.objects.create(nombre="Ana", apellido="Perez")
        cls.url = reverse("servicios:buscar_motos")

    def setUp(self):
        self.client.force_login(self.usuario)

    def htmx(self, **parametros):
        return self.client.get(self.url, parametros, HTTP_HX_REQUEST="true")

    def test_exige_login(self):
        response = TestClient().get(self.url, {"q": "juan"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_solo_acepta_get(self):
        response = self.client.post(self.url, {"q": "juan"})

        self.assertEqual(response.status_code, 405)

    def test_respuesta_htmx_es_un_combobox_con_region_de_estado(self):
        response = self.htmx(q="juan")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "servicios/partials/sugerencias_moto.html")
        self.assertNotContains(response, "<!doctype html>")
        self.assertContains(response, 'role="listbox"')
        self.assertContains(response, 'role="option"', count=2)
        self.assertContains(response, f'id="moto-opcion-{self.tornado.pk}"')
        self.assertContains(response, f'id="moto-opcion-{self.yamaha.pk}"')
        self.assertContains(
            response,
            f'href="{reverse("servicios:create")}?moto={self.tornado.pk}"',
        )
        self.assertContains(response, 'id="moto-buscador-estado"')
        self.assertContains(response, "hx-swap-oob")
        self.assertContains(response, "2 motos encontradas")
        self.assertContains(response, "Último km: 12.000")
        self.assertContains(response, "Sin km registrado")

    def test_un_solo_grupo_oculta_el_titulo_y_varios_lo_muestran(self):
        un_grupo = self.htmx(q="juan")
        self.assertContains(
            un_grupo, f'id="moto-grupo-{self.juan.pk}" class="moto-grupo-titulo visually-hidden"'
        )

        carlos = Cliente.objects.create(nombre="Carlos", apellido="Perez")
        Moto.objects.create(cliente=carlos, patente="G444HHH", marca="Honda", modelo="Wave")
        dos_grupos = self.htmx(q="perez")
        self.assertContains(dos_grupos, 'class="moto-grupo-titulo"', count=2)

    def test_respuesta_htmx_con_una_sola_moto_usa_el_singular(self):
        response = self.htmx(q="tornado")

        self.assertContains(response, "1 moto encontrada")
        self.assertNotContains(response, "1 motos")

    def test_respuesta_sin_htmx_es_la_pagina_completa_sin_roles_de_combobox(self):
        response = self.client.get(self.url, {"q": "juan"})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "servicios/buscar_motos.html")
        self.assertContains(response, "<!doctype html>")
        self.assertContains(response, 'role="search"')
        self.assertContains(response, 'name="q"')
        self.assertContains(
            response,
            f'href="{reverse("servicios:create")}?moto={self.tornado.pk}"',
        )
        self.assertNotContains(response, 'role="listbox"')
        self.assertNotContains(response, 'role="option"')
        self.assertNotContains(response, "moto-buscador-estado")

    def test_pagina_completa_pide_al_menos_dos_caracteres(self):
        response = self.client.get(self.url, {"q": "a"})

        self.assertContains(response, "Escribí al menos 2 caracteres.")
        sin_termino = self.client.get(self.url)
        self.assertNotContains(sin_termino, "Escribí al menos 2 caracteres.")

    def test_termino_vacio_o_de_un_caracter_no_devuelve_lista(self):
        for parametros in ({}, {"q": ""}, {"q": "a"}, {"q": "  "}):
            with self.subTest(parametros=parametros):
                response = self.htmx(**parametros)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, 'role="listbox"')
                self.assertContains(response, 'id="moto-buscador-estado"')

    def test_cliente_sin_motos_ofrece_agregar_una(self):
        response = self.htmx(q="ana perez")

        self.assertNotContains(response, 'role="listbox"')
        self.assertContains(response, "Ana Perez no tiene motos activas")
        self.assertContains(
            response, f'href="{reverse("motos:create")}?cliente={self.ana.pk}"'
        )

    def test_el_aviso_de_cliente_sin_motos_va_fuera_del_listbox(self):
        response = self.htmx(q="perez")

        contenido = response.content.decode()
        self.assertContains(response, 'role="listbox"')
        self.assertGreater(
            contenido.index("Ana Perez no tiene motos activas"),
            contenido.rindex("</ul>"),
        )

    def test_sin_resultados_ofrece_crear_cliente_y_moto(self):
        response = self.htmx(q="zzzzzz")

        self.assertContains(response, "No encontramos motos con «zzzzzz».")
        self.assertContains(response, f'href="{reverse("clientes:create")}"')
        self.assertContains(response, f'href="{reverse("motos:create")}"')
        self.assertContains(response, "No encontramos motos</div>")
        self.assertNotContains(response, 'role="listbox"')

    def test_aviso_de_mas_resultados_y_tope_de_ocho_opciones(self):
        cliente = Cliente.objects.create(nombre="Lucia", apellido="Torres")
        for i in range(10):
            Moto.objects.create(
                cliente=cliente, patente=f"TOP{i:03d}XY", marca="Gilera", modelo="VC"
            )

        response = self.htmx(q="gilera")

        self.assertContains(response, 'role="option"', count=8)
        self.assertContains(response, "Hay más resultados, escribí más letras")
        self.assertContains(response, "8 motos encontradas, hay más resultados")

    def test_con_ocho_exactas_no_avisa_que_hay_mas(self):
        cliente = Cliente.objects.create(nombre="Lucia", apellido="Torres")
        for i in range(8):
            Moto.objects.create(
                cliente=cliente, patente=f"TOP{i:03d}XY", marca="Gilera", modelo="VC"
            )

        response = self.htmx(q="gilera")

        self.assertContains(response, 'role="option"', count=8)
        self.assertNotContains(response, "Hay más resultados")

    def test_la_cantidad_de_consultas_no_depende_de_los_resultados(self):
        with CaptureQueriesContext(connection) as con_una:
            self.htmx(q="tornado")
        cliente = Cliente.objects.create(nombre="Lucia", apellido="Torres")
        for i in range(8):
            Moto.objects.create(
                cliente=cliente, patente=f"TOP{i:03d}XY", marca="Gilera", modelo="VC"
            )
        with CaptureQueriesContext(connection) as con_ocho:
            self.htmx(q="gilera")

        self.assertEqual(len(con_una), len(con_ocho))

    def test_un_texto_enorme_no_rompe(self):
        for texto in ("a" * 5000, "ab " * 1700, "--"):
            for encabezados in ({}, {"HTTP_HX_REQUEST": "true"}):
                with self.subTest(largo=len(texto), htmx=bool(encabezados)):
                    response = self.client.get(self.url, {"q": texto}, **encabezados)
                    self.assertEqual(response.status_code, 200)

    def test_el_termino_se_escapa(self):
        for encabezados in ({}, {"HTTP_HX_REQUEST": "true"}):
            with self.subTest(htmx=bool(encabezados)):
                response = self.client.get(
                    self.url, {"q": "<script>alert(1)</script>"}, **encabezados
                )
                self.assertNotContains(response, "<script>alert(1)</script>")
                self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
