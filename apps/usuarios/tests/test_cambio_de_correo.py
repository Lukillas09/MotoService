from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.usuarios.forms import MiCuentaForm, UsuarioUpdateForm


MENSAJE = "Ingresá tu contraseña actual para cambiar el correo."


class CambioDeCorreoRequiereContrasenaTests(TestCase):
    """Mi cuenta y la edición de usuarios comparten la misma exigencia."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="maria",
            email="maria@example.com",
            password="Clave-anterior-123",
            first_name="María",
        )
        cls.otro = get_user_model().objects.create_user(
            username="otro",
            email="otro@example.com",
            password="Clave-otro-123",
        )

    def formulario(self, tipo, **cambios):
        # Instancia nueva: un ModelForm válido copia el correo nuevo sobre ella.
        usuario = get_user_model().objects.get(pk=self.usuario.pk)
        datos = {
            "first_name": "María",
            "last_name": "",
            "email": "maria@example.com",
        }
        if tipo == "cuenta":
            datos.update(cambios)
            return MiCuentaForm(data=datos, instance=usuario)
        datos.update({"username": "maria", "rol": "USUARIO"})
        datos.update(cambios)
        return UsuarioUpdateForm(data=datos, instance=usuario, actor=usuario)

    def errores_de_contrasena(self, form):
        form.is_valid()
        return form.errors.get("contrasena_actual", [])

    def test_cambiar_el_correo_sin_contrasena_pide_la_contrasena(self):
        for tipo in ("cuenta", "usuario"):
            with self.subTest(tipo=tipo):
                form = self.formulario(tipo, email="nuevo@example.com")
                self.assertEqual(self.errores_de_contrasena(form), [MENSAJE])

    def test_contrasena_incorrecta_se_rechaza(self):
        for tipo in ("cuenta", "usuario"):
            with self.subTest(tipo=tipo):
                form = self.formulario(
                    tipo, email="nuevo@example.com", contrasena_actual="incorrecta"
                )
                self.assertEqual(self.errores_de_contrasena(form), [MENSAJE])

    def test_contrasena_correcta_permite_cambiar_el_correo(self):
        for tipo in ("cuenta", "usuario"):
            with self.subTest(tipo=tipo):
                form = self.formulario(
                    tipo,
                    email="nuevo@example.com",
                    contrasena_actual="Clave-anterior-123",
                )
                self.assertEqual(self.errores_de_contrasena(form), [])
                self.assertTrue(form.is_valid(), form.errors)

    def test_el_mismo_correo_con_otra_forma_no_pide_contrasena(self):
        for tipo in ("cuenta", "usuario"):
            with self.subTest(tipo=tipo):
                form = self.formulario(tipo, email="  MARIA@Example.com ")
                self.assertEqual(self.errores_de_contrasena(form), [])

    def test_el_propietario_edita_el_correo_de_otro_sin_contrasena(self):
        form = UsuarioUpdateForm(
            data={
                "first_name": "",
                "last_name": "",
                "username": "otro",
                "email": "otro-nuevo@example.com",
                "rol": "USUARIO",
            },
            instance=self.otro,
            actor=self.usuario,
        )

        self.assertNotIn("contrasena_actual", form.fields)
        self.assertTrue(form.is_valid(), form.errors)
