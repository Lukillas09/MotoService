# Configuración

Variables de entorno, email y prueba local. Las del despliegue (HSTS, Gunicorn, Render) están en [despliegue.md](despliegue.md).

## Variables de entorno

Copiar `.env.example` como `.env` y completar:

```env
DJANGO_DEBUG=True
SECRET_KEY=change-me
DATABASE_URL=
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=
DJANGO_SETTINGS_MODULE=config.settings.development
WHATSAPP_DEFAULT_COUNTRY_CODE=549
TALLER_NOMBRE=
DEFAULT_FROM_EMAIL=
BREVO_API_KEY=
BREVO_FROM_EMAIL=servicemoto09@gmail.com
BREVO_FROM_NAME=MotoService
PASSWORD_RESET_TIMEOUT=86400
AUTH_LOGIN_IP_MAX_ATTEMPTS=20
AUTH_LOGIN_IDENTIFIER_MAX_ATTEMPTS=10
AUTH_LOGIN_WINDOW_SECONDS=900
PASSWORD_RESET_IP_MAX_ATTEMPTS=10
PASSWORD_RESET_IDENTIFIER_MAX_ATTEMPTS=5
PASSWORD_RESET_WINDOW_SECONDS=3600
TEST_DATABASE_URL=
LISTADO_POR_PAGINA=25
LOG_LEVEL=INFO
CSP_MODO=enforce
```

`WHATSAPP_DEFAULT_COUNTRY_CODE` se usa para normalizar teléfonos sin prefijo internacional y `TALLER_NOMBRE` personaliza el mensaje precargado. En producción, `SECRET_KEY` y `DATABASE_URL` son obligatorias; `SECRET_KEY=change-me` se rechaza.

`LISTADO_POR_PAGINA` define cuántos registros muestran por página los listados de clientes, motos, servicios y alertas (entero positivo, 25 por defecto).

`LOG_LEVEL` controla el nivel de los loggers `django` y `apps` (`DEBUG`, `INFO`, `WARNING`, `ERROR` o `CRITICAL`; `INFO` por defecto y `WARNING` en tests). Los registros salen por stdout con fecha, nivel, logger y mensaje, así quedan en los logs de Render. `django.request` y `django.security` nunca bajan de `WARNING`, por lo que los errores 500 quedan registrados aunque no haya `ADMINS`. Los logs no incluyen cuerpos de email, tokens, contraseñas, destinatarios ni secretos.

`CSP_MODO` controla la Content-Security-Policy: `enforce` (por defecto, también si está vacía), `report-only` (el navegador sólo avisa en la consola) u `off`. Cualquier otro valor corta el arranque.

Los seis valores `*_MAX_ATTEMPTS` y `*_WINDOW_SECONDS` controlan las ventanas del login normal, el login del admin y la recuperación. Deben ser enteros positivos. Los contadores se guardan en PostgreSQL con sujetos HMAC, vencen por ventana y pueden purgarse sin un worker mediante `python manage.py limpiar_limites_autenticacion`.

En desarrollo, `DJANGO_DEBUG` controla el modo de depuración y la entrega de estáticos de `runserver`. Tiene prioridad sobre la variable anterior `DEBUG`, que sigue siendo compatible con valores booleanos. Valores ajenos a Django, como `DEBUG=release` heredado del entorno, utilizan el valor predeterminado de desarrollo (`True`). Producción siempre fuerza `DEBUG=False`.

El desarrollo usa `ConsoleEmailBackend`: al crear una cuenta o solicitar recuperación, el email y su enlace aparecen en la terminal de `runserver` sin contactar un proveedor. Los tests usan `locmem.EmailBackend` y nunca hacen requests reales. Producción conserva la API de email de Django y entrega mediante `BrevoEmailBackend`, el SDK oficial `brevo-python` y la API HTTPS de Brevo. No se usa SMTP.

`BREVO_FROM_EMAIL` y `BREVO_FROM_NAME` son la fuente de verdad del remitente en producción; no están hardcodeados en el backend. La configuración prevista usa el remitente verificado `MotoService <servicemoto09@gmail.com>`. `BREVO_API_KEY` es un secreto y debe existir sólo en el entorno de ejecución. `DEFAULT_FROM_EMAIL` se mantiene por compatibilidad con la API de Django y los entornos locales.

El backend requiere al menos un destinatario principal en `to`, porque la operación usada de Brevo no representa un envío dirigido sólo a `cc`/`bcc`. Brevo admite un único `reply-to`, por lo que el backend rechaza explícitamente mensajes Django con más de uno. Los adjuntos todavía no se usan en MotoService y también se rechazan de forma explícita; nunca se descarta silenciosamente información del mensaje.

Para probar localmente con SQLite, dejá `DATABASE_URL` vacío y ejecutá:

```powershell
.\.venv\Scripts\python.exe manage.py runserver 8001
```

Abrí el enlace de invitación o recuperación que Django imprime en esa misma terminal. Usá únicamente cuentas y correos ficticios durante las pruebas.
