# MotoService — gestor de taller de motos

Monolito Django modular para un taller chico (1-2 usuarios): clientes, motos, servicios,
mantenimientos, alertas, contacto por WhatsApp (`wa.me`), exportaciones CSV/Excel y backups. PWA.
Flujo central: Cliente → Moto → Servicio → Mantenimiento → Alerta → Contacto.
Las reglas de producto, UX y stack están en `AGENTS.md`: leelo antes de diseñar una funcionalidad nueva.

Stack: Python 3.13, Django 5.1/5.2, Django Templates + HTMX 1.9 + Bootstrap 5.3 (CDN en `templates/base.html`),
PostgreSQL (Supabase en producción, SQLite como fallback local), WhiteNoise, Gunicorn, Railway.
No agregar React/Vue, DRF, Celery, Redis, Supabase Auth ni dependencias nuevas sin necesidad real.

## Comandos (Windows, PowerShell, desde la raíz)

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py runserver                       # usa config.settings.development
python manage.py makemigrations <app>
python manage.py migrate
python manage.py test --settings=config.settings.test             # suite completa
python manage.py test apps.clientes --settings=config.settings.test   # una app
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

- Tests: SQLite en memoria por defecto. Los tests de PostgreSQL se omiten salvo que se defina
  `TEST_DATABASE_URL` apuntando a una base local descartable. Nunca a producción ni a Supabase.
- Antes de dar algo por terminado: `check`, `makemigrations --check` y la suite de tests en verde.

## Estructura

```
config/settings/   base.py, development.py, test.py, production.py (falla si faltan secretos)
config/urls.py     incluye las URLs de cada app con namespace
apps/<app>/        models, forms, views, urls, services.py (lógica de dominio), admin, tests/
                   apps: core, clientes, motos, servicios, mantenimientos, notificaciones,
                   exportaciones, usuarios
templates/         base.html, <app>/list|detail|form.html, <app>/partials/*.html, shared/*.html
static/            css/app.css, js/app.js, service-worker.js, manifest.webmanifest
docs/              arquitectura, modelo de datos, UI/UX, roadmap
```

## Convenciones

- Código, nombres y textos en español: `Cliente`, `cliente_list`, `cliente_create`, `creado_en`.
  Mensajes al usuario en voseo ("Ingresá el nombre del cliente.").
- Vistas basadas en funciones con `@login_required`; acciones que modifican usan `@require_POST`
  y `transaction.atomic`. Ediciones concurrentes con `select_for_update(no_key=True)`.
- URLs con `app_name`; rutas en español: `nuevo/`, `<int:pk>/editar/`, `<int:pk>/archivar/`.
  Nombres de ruta: `list`, `create`, `detail`, `update`, `archive`, `restore`.
- Borrado lógico: campo `activo` + archivar/restaurar, no `delete()`.
- Búsquedas en un `QuerySet` custom con método `buscar(termino)`.
- Lógica de dominio en `services.py`, no en vistas ni templates.
- Forms: `class XForm(BootstrapFormMixin, forms.ModelForm)` (de `apps.core.forms`), que agrega
  `form-control` / `form-select` / `form-check-input`. Mensajes de error en `Meta.error_messages`.
- Alta/edición simple: renderizar `shared/model_form.html` con `titulo`, `descripcion`,
  `texto_boton`, `cancel_url` (y `cancel_pk`).
- HTMX: la vista devuelve el parcial si `request.headers.get("HX-Request") == "true"`, si no la
  página completa. Parciales en `templates/<app>/partials/`, incluidos desde la página con
  `{% include %}` dentro de un contenedor con `id` (`#clientes-results`) y `aria-live="polite"`.
  Búsqueda en vivo: `hx-get` + `hx-target` + `hx-push-url="true"` + `delay:300ms`.
  Todo `hx-post` va dentro de un `<form>` con `{% csrf_token %}`.
- Bootstrap 5 con clases propias de `app.css` (`page-header`, `record-card`, `empty-state`,
  `status-badge`). Iconos con `{% include "shared/icon.html" with name="..." %}`. Mobile first.
- Tests: `django.test.TestCase`, `setUpTestData`, `force_login`, nombres en español
  (`test_listado_muestra_activos...`). Cada vista nueva prueba también que exige login.

## Seguridad

- Nunca commitear `.env`, `db.sqlite3`, backups ni dumps (ya están en `.gitignore`).
- Secretos solo por variables de entorno (`SECRET_KEY`, `DATABASE_URL`, `BREVO_API_KEY`, ...).
  Documentar variables nuevas en `.env.example` con valores vacíos o de ejemplo.
- No leer ni imprimir `.env`. No hardcodear credenciales ni URLs de base de datos.
- Producción: `DEBUG=False`, `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` explícitos, cookies seguras.
- Datos personales de clientes: no loguearlos ni incluirlos en mensajes de error.

## Flujo de trabajo y modelos
- El modelo principal planifica, decide y revisa. No escribe código, salvo correcciones de pocas líneas.
- Para leer e investigar el código: subagente `explorador`. Para escribir código y tests: `implementador`, un paso del plan por vez (los pasos que no tocan los mismos archivos pueden ir en paralelo). Para check, migraciones y tests: `verificador`.
- Toda tarea no trivial empieza en plan mode y espera mi aprobación antes de tocar código.
- Antes de abrir el PR, el modelo principal revisa el diff completo (`git diff main...HEAD`) contra el plan y AGENTS.md.
