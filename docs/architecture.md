# Arquitectura

El proyecto usa un monolito Django modular:

```text
Django monolitico modular -> Render (free) -> Supabase PostgreSQL (free, pooler Session)
```

Django concentra templates, autenticacion, reglas de negocio, vistas y admin en una sola aplicacion web. Las apps dentro de `apps/` separan responsabilidades sin convertir el sistema en microservicios.

La app `servicios` administra las visitas al taller y conserva una referencia histórica al cliente que era propietario al momento del registro. La app `mantenimientos` administra el catálogo, las reglas configurables, los trabajos realizados y el cálculo de próximos mantenimientos.

El alta y la edición de un servicio se ejecutan dentro de una transacción. La misma operación guarda el servicio, sincroniza sus mantenimientos y actualiza el último kilometraje conocido de la moto solo si el nuevo valor es mayor. El alta bloquea explícitamente Cliente y luego Moto; vuelve a comprobar que ambos sigan activos y conserva ese Cliente como referencia histórica. Antes de quitar un mantenimiento realizado, el servicio verifica si existe seguimiento de contacto y rechaza la edición con un error de dominio para conservar el ciclo y su historial.

La edición normal de una moto no admite reducir ni vaciar su último kilometraje conocido. Además del formulario, `Moto.save()` bloquea la fila existente cuando el guardado incluye kilometraje y rechaza instancias obsoletas que intenten sobrescribir un valor mayor. Los `update_fields` que no incluyen ese campo no lo modifican.

Render (plan free) es el hosting de la aplicacion Django. Supabase (plan free) se usa principalmente como PostgreSQL administrado en produccion.

## Producción

La configuración de producción exige `SECRET_KEY` y `DATABASE_URL`, mantiene `DEBUG=False`, requiere PostgreSQL con SSL y toma hosts y orígenes CSRF desde variables de entorno. Django confía en el encabezado `X-Forwarded-Proto` del proxy de Render, redirige a HTTPS y marca como seguras las cookies de sesión y CSRF. El rate limiting toma la IP del header configurable descripto más abajo y nunca confía en la primera entrada de `X-Forwarded-For`.

WhiteNoise sirve los estáticos generados por `collectstatic` con el backend comprimido y con manifiesto configurado mediante `STORAGES`. El service worker se renderiza desde una vista en la raíz requerida por su alcance, precarga las URLs con hash del manifiesto y la página `/offline/`, responde cache-first sólo a GET bajo `/static/` y deja las navegaciones en la red, con la página offline como respaldo sin conexión (ver docs/ui-ux.md). Un middleware central marca el HTML autenticado como `private, no-store` sin modificar estáticos, manifest, service worker, login público ni descargas con política propia. HSTS está activo en producción por un año (`SECURE_HSTS_SECONDS=31536000` en `render.yaml`), sin `includeSubDomains` ni `preload` porque el dominio es un subdominio de `onrender.com`.

La versión oficial de la aplicación se define explícitamente en `config/version.py` y llega a los templates mediante un context processor de `core`. No depende de Git ni del filesystem del contenedor, y los tags publicados deben coincidir con esa fuente de verdad.

La arquitectura evita Redis, Celery, servicios adicionales y frontend separado mientras no exista una necesidad concreta. Esto reduce costos, complejidad operativa y mantenimiento.

Las vistas privadas usan Django Auth.

Toda vista exige sesión por defecto: `LoginRequeridoPorDefecto` (`apps/core/middleware.py`) deja pasar sin iniciar sesión sólo a las vistas marcadas con `@login_not_required` (login, recuperación de contraseña, cierre de sesión, `/healthz/`, `/offline/`, `/robots.txt` y el service worker), así que una vista nueva a la que se le olvide `@login_required` nace privada. Consulta esa marca antes que `request.user` para no cargar la sesión en las rutas públicas (el healthcheck y el login siguen respondiendo si la base cae) y exceptúa el admin, que autentica con su propio login. `tests/test_acceso.py` recorre todas las rutas y falla si alguna queda pública sin figurar en su lista cerrada.

Los listados y filtros conservan un fallback HTTP normal y HTMX se limita a reemplazar resultados o mostrar el contexto de la moto seleccionada. Clientes, motos, servicios y alertas se paginan con `Paginator.get_page` (`LISTADO_POR_PAGINA`, 25 por defecto); cada QuerySet tiene orden explícito con desempate por PK y las alertas, calculadas en memoria, se paginan después de filtrar y ordenar sin alterar los conteos del encabezado ni del dashboard. HTMX no conserva historial en `localStorage`: volver atrás recarga la página completa desde el servidor.

### Arranque en Render (plan free)

`render.yaml` (Blueprint) es la única definición del despliegue. El build instala dependencias y corre `collectstatic`. El plan free no tiene pre-deploy ni shell, así que `startCommand` ejecuta `verificar_base`, `migrate --noinput` y `exec gunicorn`. `verificar_base` hace `SELECT 1` y, si la base no responde, termina con código 1 y un mensaje que sólo nombra la clase del error y qué revisar (Supabase pausado, pooler en modo Session), sin host, usuario ni URL. En PostgreSQL, y sólo cuando la migración `core.0001_unaccent` ya figura como aplicada, comprueba además que la extensión `unaccent` siga instalada (ver "Búsqueda sin tildes"). `connect_timeout=10` acota esa espera. Un deploy nuevo que no arranca o no pasa el health check se cancela y Render sigue sirviendo la versión anterior. Una instancia activa cuyo health check falla 60 s seguidos se reinicia; si la base sigue caída, el arranque vuelve a fallar hasta que la base vuelva. Como el servicio free se duerme y Render puede reiniciarlo, `migrate` también corre en cada arranque; sin migraciones pendientes es una consulta corta.

`/healthz/` es una vista de `core` pública, `GET`/`HEAD`, exenta de CSRF y fuera del rate limiting, que ejecuta `SELECT 1` y devuelve 200 o 503 con `Cache-Control: no-store` y sin datos del taller. El middleware de caché privada revisa el tipo de respuesta antes que el usuario, de modo que respuestas que no son HTML no cargan la sesión. Render envía sus health checks con el subdominio `onrender.com` como Host y los repite cada pocos segundos: producción agrega `RENDER_EXTERNAL_HOSTNAME` a `ALLOWED_HOSTS` y exime sólo `^healthz/$` de `SECURE_SSL_REDIRECT`. Un ping externo cada 10 minutos (cron-job.org) mantiene despierto al servicio y activa la base de Supabase; no hace falta infraestructura propia ni un workflow programado.

Gunicorn escucha en `0.0.0.0:$PORT` (10000 por defecto en Render) con `WEB_CONCURRENCY` workers (2, declarado en el Blueprint porque Render calcula 1 para 512 MB), timeout de 60 s y graceful timeout de 30 s, todos configurables. Su access log va a stdout sin IP, referer, user agent ni query string; una clase de logger propia reemplaza UID y token de `/accounts/reset/…/…/` por `<oculto>` y omite los `/healthz/` exitosos para que los health checks y el ping no inunden los logs.

### Base de datos en Supabase free

`DATABASE_URL` usa el pooler de Supabase en modo Session (`*.pooler.supabase.com:5432`). El host directo del plan free sólo tiene IPv6 y Render sale por IPv4. El modo Transaction (6543) no conserva la sesión entre sentencias y rompería `LOCK TABLE` (migración del email normalizado) y `select_for_update` (rate limiting y orden de locks), por eso producción se niega a arrancar con esa combinación. En modo Session cada conexión de Django ocupa una conexión real: con 2 workers y `CONN_MAX_AGE=600` hay como máximo 2 conexiones persistentes, y `CONN_HEALTH_CHECKS` descarta las que el pooler cerró o que quedaron colgadas tras el reposo del servicio.

### Data API de Supabase cerrada

MotoService usa Supabase sólo como PostgreSQL y Django entra como propietario de las tablas. Pero Supabase crea los roles `anon` y `authenticated` con permisos sobre todo lo que se cree en `public`, y su Data API (PostgREST) es pública: con la URL del proyecto y la *anon key* se podría leer `auth_user` (con los hashes de contraseña) o escribir en `django_session`.

La medida de fondo es desactivar la Data API en el panel de Supabase (Project Settings → Data API). Además, `apps/core/supabase.py` la cierra en cada `migrate` mediante `post_migrate`, para que no dependa de un click ni de que alguien recuerde repetirlo con las tablas de migraciones futuras. Sólo actúa si existen los roles `anon` o `authenticated` (SQLite, desarrollo y el PostgreSQL del CI quedan intactos) y es idempotente:

- `ENABLE ROW LEVEL SECURITY`, sin políticas, en las tablas de `public` que pertenecen al rol que migra y todavía no lo tienen. No usa `FORCE`: el propietario, que es el que usa Django, no queda sujeto al RLS.
- `REVOKE ALL` sobre tablas, secuencias y funciones de `public` a esos roles.
- `ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ...` (sin `FOR ROLE`, vale para el rol que migra), de modo que las tablas que creen migraciones futuras nacen cerradas.

Si una de estas sentencias fallara, `migrate` falla y Render conserva la versión anterior: es preferible no publicar a dejar los datos del taller expuestos. Para comprobarlo en Supabase (SQL Editor), después de un deploy, las dos consultas siguientes tienen que dar `0`:

```sql
select count(*) from information_schema.role_table_grants
where table_schema = 'public' and grantee in ('anon', 'authenticated');

select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity;
```

### Búsqueda sin tildes

Los listados de clientes, motos y servicios buscan con `unaccent__icontains` en PostgreSQL (`apps/core/busqueda.py`), de modo que "perez" encuentra "Pérez" y "munoz" encuentra "Muñoz". Teléfono y patente no cambian. El buscador de moto de Nuevo servicio (`/servicios/buscar-motos/`) reutiliza la búsqueda de motos, así que también ignora tildes en PostgreSQL. La migración `core.0001_unaccent` crea la extensión (`UnaccentExtension`) y, en la misma conexión que usa la aplicación, ejecuta `SELECT unaccent('Pérez')`: si la función no quedara visible en el `search_path` del rol que entra por el pooler de Supabase, la migración falla durante el arranque y Render conserva la versión anterior en vez de publicar una búsqueda que responde 500. No hace falta habilitarla antes desde el panel de Supabase (allí se instala en el esquema `extensions`); si se habilitara igual, `CREATE EXTENSION IF NOT EXISTS` no hace nada y la comprobación posterior sigue verificando que el rol de la aplicación vea la función.

`pg_dump --schema=public` no incluye `CREATE EXTENSION`, pero la tabla `django_migrations` sí viaja en el dump: en una base nueva restaurada la migración figuraría como aplicada sin que exista la extensión. `verificar_base` lo detecta al arrancar y pide `CREATE EXTENSION IF NOT EXISTS unaccent;` (ver `docs/backups.md`). En SQLite (desarrollo y tests) la búsqueda sigue distinguiendo tildes: `icontains` sólo ignora mayúsculas en caracteres ASCII.

### IP del cliente para el rate limiting

`AUTH_RATE_LIMIT_CLIENT_IP_HEADER` indica el header con la IP real; vacío usa `REMOTE_ADDR`. Render no documenta oficialmente este punto. Sus propios artículos indican que el tráfico público de los web services pasa por Cloudflare y su balanceador, que el proxy no limpia el `X-Forwarded-For` recibido y sólo agrega al final, y recomiendan `CF-Connecting-IP`, que Cloudflare sobrescribe. Por eso producción usa `CF-Connecting-IP` por defecto. Si se configura `X-Forwarded-For`, se toma únicamente la última entrada, agregada por el proxy, y nunca la primera, que controla el cliente; detrás de Cloudflare esa entrada es la IP del edge, que no se puede falsificar pero agrupa más clientes. Toda IP se valida, IPv6 se agrupa por /64 y un valor ausente o inválido cae a `REMOTE_ADDR`.

### Logging

`LOGGING` envía todo a stdout, que Render conserva sin servicios extra, con el formato `fecha nivel logger mensaje`. `LOG_LEVEL` regula `django` y los loggers propios bajo `apps`; `django.request` y `django.security` se mantienen en `WARNING` o más, de modo que un 500 se registra con su traceback aunque no exista `ADMINS`. Los mensajes propios sólo llevan identificadores técnicos (endpoint, clase de error, código HTTP o del proveedor, `usuario_id`) y nunca cuerpos de email, tokens, contraseñas, destinatarios ni secretos. En tests el nivel por defecto es `WARNING` y la consola usa `NullHandler`; los registros se verifican con `assertLogs`.

## Cabeceras de seguridad

`CabecerasSeguridadMiddleware` (`apps/core/middleware.py`) va segundo en `MIDDLEWARE`, justo después de `SecurityMiddleware`, para que las cabeceras lleguen también a las redirecciones al login, a las páginas de error y a los estáticos que sirve WhiteNoise. Manda siempre `Permissions-Policy` y `X-Robots-Tag: noindex, nofollow`, y la CSP según `CSP_MODO` (`enforce`, `report-only` u `off`). La política (`CSP_POLITICA` en `config/settings/base.py`) es:

```text
default-src 'self';
script-src 'self';
style-src 'self' 'unsafe-inline';
img-src 'self' data:;
font-src 'self';
connect-src 'self';
manifest-src 'self';
worker-src 'self';
form-action 'self';
frame-ancestors 'none';
base-uri 'self';
object-src 'none'
```

`style-src` admite `'unsafe-inline'` porque varios templates tienen estilos en línea: `style="--i: …"` en varias listas, `--meter-pct` en `templates/shared/medidor_service.html` y los `<style>` de `templates/error_base.html` y `templates/guia/tema.html`. `script-src` no lo admite, que es lo que protege frente a XSS: los scripts se sirven desde `static/` (el tema inicial vive en `static/js/tema-inicial.js`), HTMX se configura con `allowEval: false` e `includeIndicatorStyles: false`, y ningún template puede llevar scripts ni handlers en línea.

En desarrollo con `DEBUG=True`, la página de error técnica de Django pierde sus desplegables porque la CSP bloquea sus scripts en línea; para depurar se puede usar `CSP_MODO=report-only` en local.

La app no se indexa: además de `X-Robots-Tag`, `/robots.txt` pide `Disallow: /` y los templates declaran `<meta name="robots">`. Si algún día se agrega una página pública de venta en este mismo Django, hay que excluirla de las tres cosas.

## Concurrencia e integridad operativa

Las mutaciones que comparten filas respetan el orden `Cliente → Moto → Servicio → Tipo/Mantenimiento → Seguimiento`. Una operación bloquea solamente las filas necesarias; si no necesita una entidad anterior, puede comenzar en el siguiente nivel sin invertir el orden. Cuando hay varias filas del mismo tipo se ordenan por PK. Los locks sobre Cliente, Moto, Servicio y Seguimiento usan `FOR NO KEY UPDATE` cuando corresponde para evitar bloquear innecesariamente referencias foráneas.

Crear una Moto bloquea y revalida su Cliente. Archivar o restaurar Cliente/Moto y editar datos que compiten con esos estados ocurre dentro de `transaction.atomic`. Crear un Servicio prelee el propietario, bloquea Cliente y Moto por separado y aborta si la relación cambió; editar o cancelar bloquea Moto y luego Servicio, y la sincronización bloquea después los mantenimientos ordenados. Las acciones de seguimiento bloquean Cliente, Moto, TipoMantenimiento y finalmente Seguimiento. Así no se depende de locks implícitos producidos por joins.

## Usuarios y recuperación de acceso

La aplicación conserva `django.contrib.auth.models.User`; no define `AUTH_USER_MODEL`, perfiles paralelos ni tablas propias de roles. Un usuario es Propietario si es superuser o pertenece al Group `Propietario`. Cualquier otro usuario autenticado tiene rol Usuario. `is_staff` no interviene en esta decisión.

Además de la gestión de usuarios y las exportaciones, la **configuración de las reglas de mantenimiento** (crear, editar, desactivar y restaurar tipos) es exclusiva del Propietario, porque esas reglas gobiernan todas las alertas. Las alertas, el seguimiento de contacto y el resto de las pantallas operativas están abiertos a todas las personas autenticadas. Un Usuario que abre esas URLs recibe HTTP 403 y los enlaces no se le muestran (en su lugar ve un aviso para pedirle la configuración al Propietario).

La app `usuarios` centraliza formularios, autorización, reglas de gestión y emails. Conserva `auth.User`; su único modelo propio es el contador técnico `LimiteAutenticacion`. Sus vistas administrativas validan el rol en backend: una persona no autenticada vuelve al login y una autenticada sin rol Propietario recibe HTTP 403. Las mutaciones de estado e invitación aceptan exclusivamente POST con CSRF. Los superusers quedan protegidos frente a Propietarios normales y nunca se permite desactivar o degradar al último Propietario activo.

El alta guarda un `User` activo con contraseña no usable y, una vez cerrada la transacción, intenta enviar la invitación. Se reutilizan `default_token_generator`, UID en base64 y `PasswordResetConfirmView`; no se persisten tokens. Reenviar o cambiar el email de una cuenta pendiente renueva la contraseña no usable e invalida el enlace previo. Un fallo del proveedor conserva la cuenta pendiente y permite reintentar sin exponer detalles técnicos.

La recuperación pública usa las vistas y validadores de Django y responde de la misma manera para un correo válido, inexistente o inactivo. El email se consulta con la misma expresión normalizada que protege la base. Formularios y servicios anticipan duplicados, mientras un índice único parcial sobre `LOWER(TRIM(auth_user.email))` resuelve la carrera definitiva; una `IntegrityError` de ese índice se transforma en un error de campo sin detalles SQL. La migración bloquea `auth_user`, aborta sin modificar datos si encuentra duplicados normalizados y permite emails vacíos históricos. El timeout es configurable y por defecto dura 24 horas. Cambiar el email propio exige la contraseña actual; `PasswordChangeView` mantiene la sesión mediante el mecanismo oficial de Django.

Login y recuperación reservan cada intento antes de autenticar o enviar email. El login normal y `/admin/login/` comparten las mismas reglas, por lo que el admin no queda como vía alternativa sin protección. Existen buckets separados por IP e identificador normalizado, almacenados sólo como HMAC-SHA256 con `SECRET_KEY`; una restricción única y `select_for_update` permiten varios workers sin Redis. Login usa 20 intentos por IP y 10 por identificador cada 15 minutos; recuperación usa 10 por IP y 5 por email cada hora. Todos los valores son settings configurables. Un exceso responde HTTP 429 con `Retry-After` y texto neutro. Un fallo de base durante el flujo protegido responde HTTP 503 con `Retry-After: 60`, registra sólo endpoint y clase del error y no continúa al backend de autenticación o email. Un login válido devuelve únicamente sus propias reservas; recuperación consume el intento exista o no la cuenta. Las ventanas vencidas se reinician bajo lock y el comando `limpiar_limites_autenticacion` permite purgar filas antiguas sin cron ni worker.

El transporte se selecciona por entorno: desarrollo imprime emails en consola, tests usa memoria y producción sigue `Django email API → BrevoEmailBackend → SDK brevo-python → Brevo HTTPS API`. Invitaciones conserva `EmailMultiAlternatives` y recuperación conserva `PasswordResetView`; ninguna vista conoce a Brevo. El backend usa `BREVO_FROM_EMAIL` y `BREVO_FROM_NAME` como remitente de producción, admite texto y HTML y no registra cuerpos, tokens, destinatarios ni `BREVO_API_KEY`. La configuración prevista usa el remitente verificado `MotoService <servicemoto09@gmail.com>`. Ante un rechazo registra solamente la clase, el código HTTP y el código normalizado del proveedor, sin conservar headers, cuerpos ni mensajes potencialmente sensibles. Los enlaces absolutos se crean desde el request, por lo que `SECURE_PROXY_SSL_HEADER` preserva HTTPS detrás de Render. Ningún HTML de cuenta, usuarios o recuperación entra en la caché PWA.

## Cálculo de mantenimientos

La fuente de verdad está en `apps/mantenimientos/services.py`. Ese servicio de dominio suma meses calendario, selecciona el último mantenimiento válido por moto y tipo, calcula los límites de fecha y kilometraje y devuelve estados derivados. Dashboard, alertas y ficha de moto consumen el mismo resultado y no repiten reglas en vistas o templates. El panel «Próximos cambios» de Nuevo servicio (`/servicios/proximos-cambios/`) reutiliza ese cálculo con el kilometraje escrito o el registrado de la moto, sin persistir nada.

Solo reinicia un ciclo un `MantenimientoRealizado` asociado a un servicio `FINALIZADO` cuya fecha no sea futura. Los servicios `ABIERTO` y `CANCELADO` se conservan en el historial, pero no intervienen en este cálculo. El último registro se decide por `Servicio.fecha`, con desempate estable por identificadores.

Las alertas no se persisten. Se calculan al abrir las pantallas usando tres consultas principales: tipos activos configurados, motos activas con su cliente actual activo y mantenimientos válidos con sus relaciones precargadas. El agrupamiento por `(moto_id, tipo_id)` se realiza en memoria para evitar N+1. No se requieren caché, cron, workers, Redis ni Celery.

## Seguimiento de alertas

La app `notificaciones` consume las alertas derivadas por `mantenimientos` y les superpone el seguimiento humano. La dependencia es unidireccional: `notificaciones` usa el servicio técnico de `mantenimientos`; el cálculo técnico no conoce los estados de contacto.

Una alerta técnica (`PROXIMO` o `VENCIDO`) y su seguimiento son conceptos distintos. Contactar, posponer o acordar un turno no cambia el estado técnico. El dashboard conserva los conteos técnicos y construye su cola de atención con el estado humano efectivo.

La superposición se realiza en lote: primero se calculan las alertas, luego se consultan todos los seguimientos relevantes y se combinan en memoria por `(mantenimiento_base_id, cliente_id)`. Los eventos sólo se cargan en la vista de historial. De este modo, las cards del dashboard, el listado y la ficha de moto no generan consultas por alerta.

Cada mutación recalcula y bloquea la moto y la regla dentro de `transaction.atomic`, comprueba que el mantenimiento base enviado como referencia siga siendo el ciclo actual, bloquea o crea el seguimiento y registra su evento en la misma transacción. Esto evita aplicar una acción abierta en una página vieja a un ciclo nuevo.

WhatsApp se integra exclusivamente mediante un enlace `wa.me` generado en el servidor con el propietario actual y un mensaje precargado. No hay API, envío automático ni llamada saliente desde el backend. Abrir el enlace tampoco registra contacto: el usuario debe ejecutar explícitamente la acción POST correspondiente.

El admin de Django permite listar, buscar, filtrar y consultar seguimientos y eventos, pero no crearlos, editarlos ni eliminarlos. Todas las mutaciones continúan pasando por los servicios de dominio y sus transacciones.

## Exportaciones y backups

La app `exportaciones` lee los datos existentes mediante QuerySets explícitos y genera CSV o Excel completamente en memoria. El flujo es `Django → memoria → navegador`: los archivos no se escriben en `static`, `media` ni en el filesystem del servicio en Render, que no es persistente. La pantalla, instrucciones de backup, todos los CSV y el Excel exigen `propietario_required`: anónimos vuelven al login, Usuarios reciben HTTP 403 y Propietarios/superusers acceden. Los enlaces se ocultan para Usuarios, pero la autorización real permanece en cada view. Las descargas se entregan como adjuntos privados sin caché y neutralizan texto que una planilla podría interpretar como fórmula.

CSV y Excel son exportaciones legibles, no backups recuperables. El backup técnico sigue el flujo `management command → pg_dump → archivo local`: se ejecuta deliberadamente fuera de HTTP, limita el dump al schema `public`, usa formato custom y valida el archive con `pg_restore --list`. Las credenciales provienen de la conexión Django mediante variables `PG*`; la contraseña no forma parte de los argumentos del proceso. La restauración se documenta y se prueba primero sobre una base PostgreSQL nueva, nunca automáticamente sobre producción.

## Multi-taller futuro

La aplicacion nace para un unico taller. Aun asi, se documenta la posibilidad futura de soportar:

```text
Taller
├ Usuarios
├ Clientes
├ Motos
└ Servicios
```

No se implementa multi-tenant en esta fase para evitar complejidad prematura.
