# Despliegue

MotoService corre en Render (aplicación) y Supabase (PostgreSQL), ambos en plan free. La arquitectura de producción está en [architecture.md](architecture.md).

## Render

`render.yaml` (Blueprint) es la única definición del despliegue; no hay `Procfile` ni `railway.json`. Define un web service Python en plan free sobre la rama `main`:

- **buildCommand**: instala `requirements.txt` y corre `collectstatic` con settings de producción, así los estáticos quedan en el build. Render expone las variables del servicio durante el build, por eso `SECRET_KEY`, `DATABASE_URL` y las de Brevo ya deben existir.
- **startCommand**: `verificar_base`, `migrate --noinput` y `exec gunicorn -c gunicorn.conf.py config.wsgi:application`. El plan free no tiene pre-deploy, así que las migraciones corren en cada arranque (también al despertar). `verificar_base` hace `SELECT 1` y, si la base no responde, corta en segundos con un mensaje que indica revisar Supabase y el pooler, sin mostrar la URL.
- **healthCheckPath** `/healthz/`: Render no pasa tráfico a un deploy nuevo hasta que responde 2xx y, con el servicio activo, lo consulta cada pocos segundos; tras 60 s de fallas reinicia la instancia.
- **autoDeployTrigger** `checksPass`: cada commit en `main` se despliega cuando el CI de GitHub Actions pasa.
- `PYTHON_VERSION` fija Python 3.13 (Render exige la versión completa) y `WEB_CONCURRENCY=2` sobrescribe el valor que Render calcula para 512 MB.

`/healthz/` es público, no usa sesión, CSRF ni rate limiting, está exento de `SECURE_SSL_REDIRECT` mediante `SECURE_REDIRECT_EXEMPT` y responde `Cache-Control: no-store` con únicamente `{"status": "ok", "database": "ok"}` (200) o `{"status": "error", "database": "unavailable"}` (503) según un `SELECT 1`. Los health checks exitosos no se escriben en el access log. La conexión usa `connect_timeout=10`, ajustable con `?connect_timeout=` en `DATABASE_URL`.

`gunicorn.conf.py` escucha en `0.0.0.0:$PORT` (10000 si falta) y toma `WEB_CONCURRENCY` (2), `GUNICORN_TIMEOUT` (60 s) y `GUNICORN_GRACEFUL_TIMEOUT` (30 s) del entorno. El access log sale por stdout sin IP, referer, user agent ni query string, y oculta el token de los enlaces de invitación y recuperación.

La configuración de producción fuerza `DEBUG=False`, exige PostgreSQL con SSL, confía en `X-Forwarded-Proto` del proxy de Render, redirige a HTTPS y usa cookies seguras. Además agrega `RENDER_EXTERNAL_HOSTNAME`, que Render define y usa como Host de sus health checks, a `ALLOWED_HOSTS`.

El rate limiting toma la IP del header indicado en `AUTH_RATE_LIMIT_CLIENT_IP_HEADER` (en producción, `CF-Connecting-IP` por defecto), valida su formato y usa `REMOTE_ADDR` si falta o es inválido. Render pone Cloudflare delante de los web services: Cloudflare sobrescribe `CF-Connecting-IP`, mientras que `X-Forwarded-For` conserva lo que mande el cliente. Si se configura `X-Forwarded-For`, se usa sólo la última entrada (la del proxy), nunca la primera.

Render free no tiene shell. Para probar el envío de email después del deploy, generá una invitación o una recuperación de contraseña hacia una cuenta propia. Producción no necesita `EMAIL_HOST` ni el resto de variables SMTP, que además están bloqueadas en el plan free: MotoService usa la API HTTPS de Brevo. `BREVO_API_KEY` se configura únicamente como variable del servicio y nunca debe copiarse al repositorio, logs ni templates.

## Hosting gratuito

MotoService corre sin costo en **Render free** (aplicación) y **Supabase free** (PostgreSQL).

### Base de datos: pooler de Supabase en modo Session

`DATABASE_URL` debe ser la cadena del **Session pooler** de Supabase (Connect → Connection string → Session pooler):

```text
postgresql://postgres.<project-ref>:<contraseña>@aws-0-<región>.pooler.supabase.com:5432/postgres
```

- El host directo `db.<project-ref>.supabase.co` del plan free es sólo IPv6 y Render sale por IPv4: no conecta.
- No uses el **Transaction pooler** (puerto 6543): no conserva la sesión entre sentencias y rompe `LOCK TABLE` y `select_for_update`, de los que dependen las migraciones, el rate limiting y la concurrencia. Producción se niega a arrancar si detecta `*.pooler.supabase.com:6543`.
- En modo Session cada conexión de Django ocupa una conexión real del pooler. Con 2 workers y `CONN_MAX_AGE=600` se mantienen como máximo 2 conexiones persistentes, muy por debajo del límite del plan free. `CONN_HEALTH_CHECKS` verifica cada conexión antes de reutilizarla, lo que cubre cierres por inactividad del pooler o el reposo de Render.

### Desactivar la Data API de Supabase

MotoService no usa la Data API (PostgREST) de Supabase: Django accede directo a PostgreSQL. Dejarla activa expone con la *anon key*, que Supabase considera pública, las tablas del taller. Desactivala una vez creado el proyecto: **Project Settings → Data API** (desactivar, o sacar `public` de los esquemas expuestos).

Como segunda barrera, cada `migrate` (incluido el del arranque en Render) activa RLS sin políticas y quita los permisos de `anon` y `authenticated` sobre las tablas de `public`, también las de migraciones futuras. No requiere configuración y no hace nada fuera de Supabase. Detalle y consultas de verificación en [architecture.md](architecture.md).

### Crear el servicio desde el Blueprint

1. Creá el proyecto en Supabase, desactivá la Data API (ver arriba) y copiá la cadena del Session pooler.
2. Si querés, ajustá `region` en `render.yaml` a la región de Render más cercana a Supabase; no se puede cambiar después.
3. En Render: **New → Blueprint**, conectá el repositorio de GitHub y elegí la rama `main`. Render detecta `render.yaml`.
4. Render pide los valores marcados con `sync: false`. Ejemplos:

   ```env
   SECRET_KEY=<cadena aleatoria larga: python -c "import secrets; print(secrets.token_urlsafe(50))">
   DATABASE_URL=postgresql://postgres.<project-ref>:<contraseña>@aws-0-<región>.pooler.supabase.com:5432/postgres
   ALLOWED_HOSTS=<app>.onrender.com
   CSRF_TRUSTED_ORIGINS=https://<app>.onrender.com
   BREVO_API_KEY=<clave de Brevo>
   BREVO_FROM_EMAIL=servicemoto09@gmail.com
   BREVO_FROM_NAME=MotoService
   TALLER_NOMBRE=<nombre del taller; puede quedar vacío>
   ```

   Opcionales, desde Environment en el dashboard: `CSP_MODO`, `WHATSAPP_DEFAULT_COUNTRY_CODE`, `LOG_LEVEL`, `LISTADO_POR_PAGINA`, `AUTH_RATE_LIMIT_CLIENT_IP_HEADER`, `GUNICORN_TIMEOUT`, `GUNICORN_GRACEFUL_TIMEOUT`, `PASSWORD_RESET_TIMEOUT` y los límites `AUTH_LOGIN_*` / `PASSWORD_RESET_*`.
5. **Apply**. El primer deploy construye, migra y arranca. Verificá `https://<app>.onrender.com/healthz/`: tiene que responder `{"status": "ok", "database": "ok"}`.
6. Creá el primer Propietario desde tu PC, porque Render free no tiene shell: con `DATABASE_URL` del Session pooler definida sólo en esa terminal (nunca en un archivo versionado), corré `python manage.py createsuperuser`.

### Región de Render y distancia a Supabase

Producción corre en Render `oregon` y la base está en Supabase `ca-central-1` (Montreal): cada consulta SQL cruza el continente. Medición del 2026-12-11, desde fuera y sin sesión: `/healthz/` (con un `SELECT 1`) tarda 320 ms de mediana contra 196 ms de `/offline/` (sin base), unos 123 ms de diferencia, que equivalen a unos 60 ms por consulta (con `CONN_HEALTH_CHECKS` hay además una verificación por conexión reutilizada). Con las consultas por página medidas en la auditoría, el costo extra estimado es de +0,3 s en Nuevo servicio (4 consultas), +0,4 s en Alertas (6), +0,6 s en la ficha de moto (9) y +0,7 s en el dashboard (11).

**Decisión: se mantiene la región.** Para un taller de 1 o 2 usuarios la diferencia es aceptable y evita recrear el servicio. Si el uso crece o el taller se queja de lentitud, la opción más barata es recrear el servicio de Render en `virginia` u `ohio` (más cerca de Montreal) y actualizar `region` en `render.yaml`: la región no se puede cambiar en un servicio existente, no se migra ningún dato, pero cambia el nombre `.onrender.com`, así que hay que rehacer el ping de cron-job.org y reinstalar la PWA. Después conviene repetir esta misma medición.

### Ping cada 10 minutos (cron-job.org)

Render free duerme el servicio tras 15 minutos sin tráfico y Supabase free pausa los proyectos inactivos. Un ping externo evita ambas cosas sin infraestructura propia:

1. Creá una cuenta en [cron-job.org](https://cron-job.org) y un cronjob nuevo.
2. URL: `https://<app>.onrender.com/healthz/`, método GET.
3. Programación: cada 10 minutos.
4. Activá las notificaciones por falla: un 503 indica que la base no responde.

Cada ping ejecuta un `SELECT 1`, no crea sesión ni consume el rate limiting y no se escribe en el access log si responde 200.

En producción el ping apunta a `https://motoservice-xar1.onrender.com/healthz/`. Las alertas por falla llegan al email configurado en el cronjob (se define con el taller; no se escriben direcciones en el repositorio). Para comprobar que funciona, el historial de cron-job.org tiene que mostrar respuestas 200 y, tras 20 minutos sin tráfico propio, `/healthz/` tiene que responder en menos de 2 segundos (un arranque en frío de Render free tarda decenas de segundos).

### Seguridad: cabeceras y buscadores

- **Content-Security-Policy** se aplica por defecto. Si algo se rompe, poné `CSP_MODO=report-only` en Environment del panel de Render (reinicia el servicio, sin deploy de código); `off` la quita. Para volver, borrá la variable. No está en `render.yaml` para que el Blueprint no pise ese cambio.
- **Permissions-Policy** deshabilita cámara, micrófono, geolocalización, pagos, USB y Topics.
- **La app no se indexa**: `/robots.txt` con `Disallow: /`, encabezado `X-Robots-Tag` y `<meta name="robots">`. Aviso: con `Disallow: /`, algunos bots de vista previa que respetan `robots.txt` pueden no armar la tarjeta al compartir el link.

### HSTS

`render.yaml` declara `SECURE_HSTS_SECONDS=31536000` (1 año), así que producción envía `Strict-Transport-Security`. Un navegador que recibió el encabezado no vuelve a HTTP hasta que vence ese plazo, aunque después se apague. `includeSubDomains` y `preload` siguen apagados: el dominio es un subdominio de `onrender.com`.

El default de los settings sigue en `0` (apagado). Para cambiar el valor de producción editá `render.yaml`, porque el Blueprint pisa lo que se cambie desde el panel. Si se pasa a un dominio propio, conviene subirlo de a poco (`3600`, `86400` y recién después `31536000`), a medida que todo el sitio responda bien por HTTPS.

| Variable | Default | Qué hace |
| --- | --- | --- |
| `SECURE_HSTS_SECONDS` | `0` | Entero `>= 0`. Con valor, Django envía `Strict-Transport-Security`. |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | `false` | Extiende el HSTS a todos los subdominios; activalo sólo si todos sirven HTTPS. |
| `SECURE_HSTS_PRELOAD` | `false` | Sólo declara la intención de entrar en la lista de precarga de los navegadores (hstspreload.org); es muy difícil de revertir, no lo actives si no vas a registrar el dominio. |

Un valor inválido (`una hora`, `-1`, `ture`) corta el arranque con un mensaje claro, en lugar de dejar el HSTS apagado sin que se note. Con `SECURE_HSTS_SECONDS` solo, `check --deploy` pasa de `W004` a `W005` (subdominios) y `W021` (preload): son recomendaciones sobre el mismo encabezado. `check --deploy` sólo queda sin avisos con las tres variables activas; decidí cada una según lo anterior.

### Backups

Render free no tiene shell ni discos persistentes, así que el backup con `pg_dump` se corre **desde tu PC** contra Supabase, con las herramientas cliente de PostgreSQL (versión mayor igual o más nueva que la del servidor) y `DATABASE_URL` apuntando al Session pooler sólo en esa terminal:

```text
python manage.py backup_database --output-dir "/ruta/privada/MotoService"
```

El procedimiento completo está en [backups.md](backups.md).

### Limitaciones del plan free

- Si el ping falla o se desactiva, el servicio se duerme y el primer acceso tarda alrededor de un minuto, más el tiempo de `migrate` al arrancar.
- Render da 750 horas de instancia free por mes y por workspace. Un servicio despierto todo el mes usa unas 744 h, así que no conviene tener otro servicio free activo en el mismo workspace.
- Render puede reiniciar las instancias free en cualquier momento. Cada arranque vuelve a verificar la base y migrar; si la base no responde, el arranque falla hasta que vuelva.
- Sin discos persistentes: nada del negocio se guarda en el filesystem del servicio.
- Puertos SMTP bloqueados: no afecta, el email sale por la API HTTPS de Brevo.

## Integración continua

`.github/workflows/tests.yml` corre en cada push y pull request con Python 3.13 y un service `postgres:17` propio del job. Define `TEST_DATABASE_URL` hacia ese service, de modo que los tests de concurrencia e índice de email normalizado se ejecutan en vez de omitirse; un paso previo falla si la conexión no es PostgreSQL. El job ejecuta `makemigrations --check --dry-run`, `check`, `check --deploy` con settings de producción y valores ficticios, y la suite completa. La única advertencia esperada de `check --deploy` en el CI es `security.W004` (HSTS): el CI no lee `render.yaml`, que es donde producción lo activa.

Dependabot (`.github/dependabot.yml`) abre cada semana PRs agrupados para las dependencias de Python y las acciones de GitHub. No propone versiones por encima de los techos de `requirements.txt` (Django sigue en la LTS 5.2): si subís un techo ahí, subilo también en ese archivo.
