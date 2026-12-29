# MotoService

[![Tests](https://github.com/Lukillas09/MotoService/actions/workflows/tests.yml/badge.svg)](https://github.com/Lukillas09/MotoService/actions/workflows/tests.yml)

Aplicación web para un taller de motos. Guarda el historial de cada moto, calcula cuándo le toca el próximo mantenimiento y le dice al taller a qué clientes conviene escribirles hoy.

Está en producción para un taller chico, corre sin costo de hosting y se instala en el celular como una app.

```text
Cliente → Moto → Servicio → Mantenimiento → Alerta → Contacto
```

![Inicio con los mantenimientos que requieren atención](docs/capturas/inicio.webp)

Versión actual: **v1.3.8**, definida en `config/version.py`.

## Capturas

Todas usan clientes, motos y patentes ficticios.

| Alertas y seguimiento | Nuevo servicio con próximos cambios |
| --- | --- |
| ![Alertas de mantenimiento con filtros por estado](docs/capturas/alertas.webp) | ![Formulario de servicio que calcula qué mantenimiento está vencido](docs/capturas/nuevo-servicio.webp) |
| **Ficha de la moto** | **Historial de servicios** |
| ![Ficha con patente, propietario y estado de mantenimientos](docs/capturas/ficha-moto.webp) | ![Lista de servicios con filtros](docs/capturas/servicios.webp) |

### Modo oscuro

![Inicio en modo oscuro](docs/capturas/inicio-oscuro.webp)

### En el celular

| Inicio | Ficha de la moto | Alertas |
| --- | --- | --- |
| <img src="docs/capturas/inicio-celular.webp" alt="Inicio en un celular" width="240"> | <img src="docs/capturas/ficha-moto-celular.webp" alt="Ficha de una moto en un celular" width="240"> | <img src="docs/capturas/alertas-celular.webp" alt="Alertas en un celular" width="240"> |

## Qué hace

**Taller**

- Clientes y motos con alta, edición, búsqueda y archivado reversible.
- Servicios con fecha, estado, kilometraje, trabajos, precio y observaciones.
- Buscador de moto por patente, cliente, marca, modelo o teléfono, usable con teclado y también sin JavaScript.
- Historial completo por moto, que conserva quién era el dueño en cada visita.

**Mantenimientos y contacto**

- Reglas configurables por meses, por kilómetros o por ambos.
- Panel «Próximos cambios»: al escribir el kilometraje muestra qué está vencido y cuánto falta para el resto.
- Cola de alertas ordenada por urgencia, con filtros por estado técnico y de seguimiento.
- WhatsApp con el mensaje ya escrito, y registro de cada contacto: contactado, pospuesto, con turno o no interesado.

**Gestión**

- Dos roles, Propietario y Usuario, con invitación por email y recuperación de contraseña.
- Exportación a CSV y a un Excel completo, y backup recuperable de PostgreSQL.
- Guía de uso integrada, con búsqueda y preguntas frecuentes.
- Modo claro, oscuro o automático.

## Decisiones técnicas

- **Las alertas no se guardan, se calculan.** El estado técnico sale del último servicio, la fecha y el kilometraje en cada consulta, así que nunca queda desactualizado ni necesita tareas programadas.
- **El estado técnico y el contacto van separados.** Llamar a un cliente no cambia el vencimiento. Cada seguimiento queda atado al ciclo de mantenimiento y al dueño de ese momento.
- **El kilometraje es el último conocido.** Nunca se estima ni puede bajar en una edición normal de la moto.
- **Concurrencia con bloqueos ordenados.** Las operaciones bloquean siempre en el mismo orden para evitar conflictos, y el CI lo prueba sobre PostgreSQL real.
- **Datos privados fuera de la caché.** El service worker sólo guarda archivos estáticos y la página sin conexión.
- **Sin terceros en el navegador.** Bootstrap, HTMX y las tipografías se sirven desde el proyecto, con una Content-Security-Policy activa.

## Stack

| Área | Tecnología |
| --- | --- |
| Backend | Python 3.13, Django 5.2 LTS |
| Frontend | Django Templates, HTMX y Bootstrap 5, sin paso de build |
| Base de datos | PostgreSQL en Supabase; SQLite en desarrollo |
| Hosting | Render, Gunicorn y WhiteNoise |
| Email | API de Brevo |
| Exportaciones | CSV y Excel con `openpyxl` |
| Calidad | GitHub Actions sobre PostgreSQL 17 y Dependabot |

## Instalación local

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Linux o macOS:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abrí `http://127.0.0.1:8000/` e ingresá con el usuario creado, que entra como Propietario. Con `DATABASE_URL` vacío se usa SQLite, y los emails aparecen en la terminal.

| Ruta | Pantalla | Acceso |
| --- | --- | --- |
| `/` | Inicio | Todos |
| `/clientes/`, `/motos/`, `/servicios/` | Listados y fichas | Todos |
| `/mantenimientos/` | Alertas y seguimiento | Todos |
| `/guia/`, `/cuenta/` | Guía de uso y Mi cuenta | Todos |
| `/mantenimientos/configuracion/` | Reglas de mantenimiento | Propietario |
| `/exportaciones/`, `/usuarios/` | Exportaciones y usuarios | Propietario |
| `/healthz/` | Estado del servicio | Público |

«Todos» son las personas con sesión iniciada: no hay registro público. Cada cuenta la crea un Propietario, y la persona recibe un enlace de 24 horas para elegir su contraseña.

Las variables de entorno están explicadas en [docs/configuracion.md](docs/configuracion.md).

## Tests

```powershell
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test --settings=config.settings.test
```

La suite tiene más de 800 tests. En local usa SQLite en memoria y omite los que necesitan PostgreSQL. Para correrlos, definí `TEST_DATABASE_URL` con una base local descartable, nunca la de producción.

[`tests.yml`](.github/workflows/tests.yml) corre en cada push y pull request con PostgreSQL 17, así que ahí no se omite la concurrencia. También revisa las migraciones y la configuración de producción con valores ficticios. Dependabot propone actualizaciones de dependencias cada semana.

## Hosting gratuito

La aplicación corre en Render y la base en Supabase, los dos en plan free. `render.yaml` es la única definición del despliegue, y cada commit en `main` se publica cuando pasa el CI.

La puesta en marcha, el pooler de Supabase, el ping que evita que el servicio se duerma, las cabeceras de seguridad, HSTS y los límites del plan están en [docs/despliegue.md](docs/despliegue.md).

## Exportaciones y backups

Las exportaciones sirven para analizar o trasladar datos, pero no reemplazan un backup. El backup recuperable se genera desde una computadora de confianza, con las herramientas cliente de PostgreSQL:

```text
python manage.py backup_database --output-dir "/ruta/privada/MotoService"
```

El procedimiento de validación y restauración está en [docs/backups.md](docs/backups.md).

## Estructura

```text
MotoService/
├── .github/             CI y Dependabot
├── apps/
│   ├── core/            inicio, búsqueda, guía y PWA
│   ├── clientes/        clientes
│   ├── motos/           motos y propietarios
│   ├── servicios/       visitas al taller
│   ├── mantenimientos/  reglas y cálculo de vencimientos
│   ├── notificaciones/  alertas, seguimiento y WhatsApp
│   ├── exportaciones/   CSV, Excel y backup
│   └── usuarios/        cuentas, roles y límites de ingreso
├── config/              settings por entorno, URLs y versión
├── docs/                documentación y capturas
├── static/              CSS, JavaScript, fuentes, iconos y guía
├── templates/           plantillas
├── tests/               tests generales
├── gunicorn.conf.py     servidor de producción
└── render.yaml          despliegue
```

## Documentación

| Tema | Documentos |
| --- | --- |
| Producto | [Visión](docs/product-vision.md) · [Roadmap e historial](docs/roadmap.md) |
| Arquitectura | [Arquitectura](docs/architecture.md) · [Modelo de datos](docs/data-model.md) · [Configuración](docs/configuracion.md) |
| Interfaz | [UI/UX](docs/ui-ux.md) · [Guía de uso y capturas](docs/guia.md) |
| Operación | [Despliegue](docs/despliegue.md) · [Backups](docs/backups.md) |
| Calidad | [Auditoría de diciembre de 2026](docs/auditoria-2026-12-09.md) |

## Autor

Lucas Martínez, estudiante de Ingeniería en Sistemas de Información en la UTN · [github.com/Lukillas09](https://github.com/Lukillas09)

## Licencia

MotoService™ es software propietario. © 2026 Lucas Martínez. Todos los derechos reservados.

Que el repositorio sea público no concede ninguna licencia de uso, copia ni distribución. Las condiciones completas están en [`LICENSE`](LICENSE), los componentes de terceros en [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) y la plantilla de acuerdo para talleres en [`docs/licencia-cliente.md`](docs/licencia-cliente.md).
