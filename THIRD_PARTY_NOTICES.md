# Avisos de terceros

MotoService © 2026 Lucas Martínez se rige por [`LICENSE`](LICENSE). Ese documento **no** cubre los componentes de esta lista: cada uno conserva su autoría y se usa bajo su propia licencia. Incluirlos acá no transfiere derechos sobre ellos.

## Incluidos en el repositorio

| Componente | Versión | Uso | Licencia | Texto de la licencia |
| --- | --- | --- | --- | --- |
| Bootstrap | 5.3.3 | Estilos y componentes de la interfaz | MIT | [`static/vendor/bootstrap/LICENSE`](static/vendor/bootstrap/LICENSE) |
| HTMX | 1.9.12 | Actualización parcial de páginas | Zero-Clause BSD (0BSD) | [`static/vendor/htmx/LICENSE`](static/vendor/htmx/LICENSE) |
| Barlow (subconjunto latino, woff2) | — | Tipografía de la interfaz | SIL Open Font License 1.1 | [`static/fonts/barlow/OFL.txt`](static/fonts/barlow/OFL.txt) |

Los archivos de Bootstrap, HTMX y Barlow se sirven desde el propio dominio, no desde un CDN. El origen, los hashes y la única modificación (se quitó la línea `sourceMappingURL` de Bootstrap) están en [`docs/ui-ux.md`](docs/ui-ux.md).

## Dependencias de Python

No están en el repositorio: `pip install -r requirements.txt` las descarga al instalar o desplegar. Las versiones son las resueltas al preparar la versión 1.1.0; `requirements.txt` fija solo rangos.

| Paquete | Versión | Licencia |
| --- | --- | --- |
| Django | 5.2.17 | BSD-3-Clause |
| gunicorn | 23.0.0 | MIT |
| psycopg | 3.2.13 | LGPL-3.0 |
| psycopg-binary | 3.2.13 | LGPL-3.0 |
| dj-database-url | 2.3.0 | BSD |
| python-dotenv | 1.2.3 | BSD-3-Clause |
| whitenoise | 6.12.0 | MIT |
| openpyxl | 3.1.5 | MIT |
| brevo-python | 5.0.2 | MIT (la declara el repositorio del proyecto; los metadatos del paquete no traen la licencia) |

Las licencias salen de los metadatos de cada paquete instalado. Las dependencias de estos paquetes (por ejemplo `asgiref`, `sqlparse`, `et_xmlfile`) también se instalan con `pip` y conservan sus licencias. `psycopg` se usa sin modificar, como librería.

## Servicios externos

MotoService se despliega sobre servicios de terceros (Render, Supabase, Brevo, GitHub). No forman parte del Software ni se redistribuyen; cada uno se rige por sus propios términos.

## Recursos gráficos propios

El logo e isotipo (`static/icons/motoservice-mark*.png`), los íconos de la aplicación y de la PWA (`static/icons/`), el sprite de íconos (`static/icons/ui.svg`) y las ilustraciones se generaron con asistencia de herramientas de inteligencia artificial. El Titular reclama los derechos que le correspondan sobre ellos, en la medida en que sean protegibles; según el país, su protección por derecho de autor puede ser limitada, y el Titular se reserva además las acciones que le correspondan sobre el nombre y el logo como marca (ver [`LICENSE`](LICENSE), punto 2). Las capturas de la Guía son de la propia aplicación con datos ficticios ([`docs/guia.md`](docs/guia.md)).
