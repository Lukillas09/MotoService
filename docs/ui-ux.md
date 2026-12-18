# Sistema de interfaz y experiencia de usuario

La interfaz de MotoService está orientada a responder primero qué requiere atención, sobre qué moto, para qué cliente y qué acción puede realizar el taller. Usa Django Templates, Bootstrap 5, HTMX y JavaScript pequeño; no funciona como una SPA.

## Sistema visual

El CSS propio vive en `static/css/`, dividido por responsabilidad y cargado sin build step mediante `<link>` en este orden desde `base.html`:

1. `tokens.css`: variables de color, superficies, bordes, radios, sombras, espacios y tiempos.
2. `base.css`: fuentes Barlow (`@font-face`), reset mínimo, tipografía, foco, marca, shell autenticado (sidebar, topbar, contenido), encabezados de página, shell público y versión.
3. `components.css`: cards, botones, modal de confirmación, formularios, filtros, badges, patente Mercosur, medidor de próximo service, moto genérica, cards de persona y contacto, detalle, estados vacíos, toasts, barra de carga y paginación.
4. `pages.css`: dashboard, búsqueda, ficha de moto, historial, alertas y seguimiento, formulario de servicio, exportaciones, login, guía y usuarios.
5. `responsive.css`: media queries por ancho y `prefers-reduced-motion`; va después de componentes y páginas para ganarles.
6. `utilities.css`: utilidades de una responsabilidad, al final.

No se usa `@import`, que encadenaría descargas. La alternativa de un único archivo sin `@import` sólo es posible concatenando, es decir, con un build step. Los seis `<link>` se piden en paralelo, WhiteNoise los sirve con hash y caché inmutable, y el service worker los precarga. La división se verificó con capturas píxel a píxel de 19 pantallas en escritorio y móvil, además de hover y offcanvas abiertos.

Quedan doce `!important`, todos necesarios:

- `.text-secondary` (`utilities.css`) reemplaza una utilidad de Bootstrap que ya usa `!important`.
- Los nueve de `prefers-reduced-motion` (`responsive.css`) tienen que ganarle a cualquier transición o animación: cinco en la regla universal (uno anula las demoras escalonadas para que nada quede invisible esperando), uno que deja quietos los bucles, uno que quita la transición de `.collapsing` y dos que devuelven los fundidos de Bootstrap.
- `[hidden]` en el buscador de moto (`pages.css`): un `display` de autor anularía el atributo.
- `.theme-switching` (`tokens.css`) anula las transiciones mientras cambia el tema.

Se quitaron diez que no hacían falta:

- El borde de `.card` y, con él, los de `.empty-state` y `.record-card:hover`, que sólo existían para ganarle.
- El `border: 0` de `.dashboard-hero` y el `box-shadow: none` de `.quick-search-card .input-group`, que no competían con ninguna regla.
- Los anchos y bordes de los offcanvas (`.follow-up-drawer`, `.mobile-more`), que ahora usan las variables `--bs-offcanvas-width` y `--bs-offcanvas-border-color` de Bootstrap.

Los tokens principales viven en `static/css/tokens.css`.

### Mundo visual: «Patente y libreta de service»

El rediseño de diciembre de 2026 parte de referentes del rubro (los tableros de trabajo de Shopmonkey y Tekmetric, las colas de recordatorios por km y fecha de Autoflow y Motive) y de tres restricciones fijas: el azul del logo como color de marca, sin verde mezclado; el logo y los iconos actuales; y motos sin fotos.

- **Riel lateral azul profundo** (`--rail-*`): el azul del logo llevado a tinta, igual en claro y oscuro. El ítem activo es una pastilla `#075ee5` con texto blanco. En móvil, la barra inferior usa el mismo riel. Su botón central es la píldora «+» con la palabra «Servicio» debajo, a la altura de las etiquetas de los otros ítems; el nombre accesible es «Nuevo servicio» (`aria-label`) y la píldora queda fuera del árbol de accesibilidad (`aria-hidden`).
- **Fondo de papel frío** (`--surface-secondary` `#f1f4f9`) con cards blancas, bordes finos y sombras con desplazamiento. Radios de 4 a 18 px: precisos, no inflados.
- **Tipografía Barlow**, servida desde `static/fonts/barlow/` (OFL 1.1, sin CDN, sólo subconjunto latino, ~135 KB en seis archivos woff2 con `font-display: swap`; tres se precargan y el service worker los guarda). Barlow nace de las patentes y la señalética vial: Barlow Semi Condensed 700 para títulos y números grandes, Barlow 400–600 para texto. Las cifras usan números tabulares.
- **Patente Mercosur** (`.plate-chip`, `.plate-chip-lg`): placa blanca con franja azul arriba y letras negras espaciadas. Es la cara de cada moto en todas las pantallas.
- **Medidor de próximo service** (`templates/shared/medidor_service.html`, `.service-meter`): barra con marcas cada cuarto que muestra cuánto del intervalo se consumió según el límite que llega primero (`ResultadoMantenimiento.avance_porcentaje`), con el texto «Faltan 571 km», «Vencido hace 12 días», etc. Sólo lo vencido va en rojo y lo próximo en ámbar; el color nunca es la única pista. Aparece en Inicio, Alertas y la ficha de la moto.
- **Estados**: «Vencido» y «Próximo» son carteles en versalitas con un punto de color (el de «Vencido» late suave); «Al día», «Sin registro» y «Datos insuficientes» son texto apagado con punto, sin caja (ver «Sistema visual (1.3.8)»).
- **Inicio «Hoy en el taller»**: tira única de tres indicadores (vencidos, próximos y en el taller; Clientes y Motos ya están en la navegación), la cola «Requieren atención» con patente, medidor y acciones, y los últimos servicios con la fecha como sello de libreta.
  - El cartel de la cola dice «N por resolver» (los pendientes de contactar) y va al lado del título «Requieren atención», en escritorio y en celular (si no entra al lado, baja entero). Debajo, una línea «M en espera (pospuestos, con turno o no interesados)» enlaza a Alertas con el seguimiento en «todos». Solo aparece si hay alertas en espera, y por resolver + en espera = vencidos + próximos de la tira (`ResumenSeguimientos.en_espera`). Hasta 575 px se oculta el subtítulo «Lo que hay que resolver, lo más urgente primero.» y la línea «en espera» queda directamente bajo el título.
  - En cada fila de la cola, toda la zona de patente, moto y cliente es un enlace a la ficha de la moto (`.attention-row-moto`), no solo el título. Solo esa zona reacciona al toque: WhatsApp y Seguimiento no oscurecen la fila. En el celular los dos badges de la alerta (estado técnico y de seguimiento) van juntos, en su propia línea bajo el nombre del mantenimiento.
  - En el celular (hasta 767 px) la tira queda en una sola fila con etiquetas cortas («Vencidos», «Próximos», «En el taller»; el texto largo sigue en el `aria-label`). Hasta 991 px, donde Inicio ya tiene su buscador en la página, no se muestra la lupa de la barra superior (`block topbar_busqueda` vacío en `dashboard.html`). Hasta 575 px los íconos de la barra superior miden 44 px y se redujo el aire entre bloques de Inicio para que la primera alerta, con su botón de WhatsApp, entre en la primera pantalla también a 360×740.
  - En «Últimos servicios» la patente va al lado del modelo. El estado solo se dibuja si el servicio no está Finalizado (ver «Listas y fichas»). Hasta 575 px se oculta el saludo (queda la fecha) y la columna del estado: los servicios no finalizados muestran la palabra del estado en la línea del cliente.
- **Ficha de moto**: la patente grande encabeza la ficha, así que la grilla de datos clave muestra solo Año y Kilometraje (con «Sin registrar» si falta alguno), y el historial se dibuja como libreta de service sobre una línea de tiempo. En el celular, el botón del historial dice «+ Servicio» (el nombre accesible sigue siendo «Nuevo servicio»).
- **Listas y fichas** (1.3.6): cada pantalla muestra solo lo necesario y deja la acción donde el dedo ya está. Son cinco patrones, que conviene repetir en las pantallas nuevas.
  - **Fila o tarjeta enlazada.** Tocar la fila o la tarjeta abre el registro; no hay botones «Ver cliente», «Ver moto» ni «Ver servicio». En clientes, en motos y en las motos de la ficha del cliente, el nombre es un `.stretched-link` que cubre toda la tarjeta (`.person-card-link`, `.moto-card-link`): los botones de la tarjeta (Contactar, Restaurar) quedan por encima, la tarjeta se hunde al apretarla, salvo que se toque uno de sus botones, y el foco de teclado se dibuja alrededor de toda la tarjeta (`.record-card:has(.stretched-link:focus-visible)`). En Servicios cada fila es un `<a class="service-row">` completo. En Alertas el enlace es el bloque de mantenimiento, moto y patente (`.alert-moto-link`). Solo quedan visibles las acciones que hacen otra cosa: Contactar, Restaurar, WhatsApp y Gestionar. Editar vive en la ficha. La lista de Motos adoptó el mismo patrón en la versión 1.3.7.
  - **El estado, solo cuando se sale de lo normal.** El badge de un servicio aparece solo si está Abierto o Cancelado (Finalizado es lo normal): en la lista de Servicios, en el historial de la ficha de la moto y en «Últimos servicios» de Inicio. Las fichas de cliente y de moto ya no llevan badge «Activo» o «Activa»; solo se marca lo que está archivado.
  - **Campos vacíos ocultos.** «Datos de contacto» (cliente) e «Información de la moto» muestran solo lo cargado y, mientras falte algo, un enlace «Completar datos» a la edición. Si no hay nada cargado, una línea lo dice. Los datos clave de la cabecera de la moto (Año y Kilometraje) sí se muestran siempre, con «Sin registrar».
  - **Archivar, discreto.** Es una acción destructiva y poco frecuente: un botón de texto rojo sin borde (`.btn.btn-link.btn-archivar`, con `--color-danger-strong`, subrayado al apuntar o enfocar y 44 px de alto), separado de las acciones principales. En pantallas anchas va al final de la fila de acciones; en el celular (hasta 767 px), en su propia fila. Sigue pidiendo confirmación con el modal de siempre. Restaurar, en cambio, es un botón verde lleno.
  - **Encabezado de tabla único.** Desde 992 px, la lista de Servicios (`.service-table-head`) y el Estado de mantenimientos de la ficha de la moto (`.maintenance-state-head`) dibujan una sola fila de encabezado (`aria-hidden`) que comparte columnas con cada fila: Fecha · Moto · Cliente · Trabajos · Km/precio · Estado en Servicios. Las etiquetas de cada fila (`.service-row-label`, `.maintenance-state-label`) quedan solo para lectores de pantalla, con recorte de 1 px y sin `display: none`, que las sacaría del árbol de accesibilidad. Debajo de 992 px el encabezado desaparece: en Servicios la posición nombra cada dato y en Estado de mantenimientos las etiquetas vuelven a verse.

  Además, en Alertas: Estado técnico y Seguimiento son solo las píldoras; el formulario de abajo tiene Buscar y Mantenimiento y guarda la píldora elegida en campos ocultos, así que buscar no la pierde. El encabezado ya no tiene «Configurar reglas»: las reglas se abren desde la pestaña «Configuración» (solo Propietario).
- Se retiraron las etiquetas sobre los títulos (`page-eyebrow`), el hero con degradé y las cuatro tarjetas iguales de KPIs.

Los estados técnicos y humanos permanecen separados:

- técnico: vencido, próximo, al día, sin registro y datos insuficientes;
- seguimiento: pendiente, contactado, pospuesto, turno acordado y no interesado.

Las clases de badges se resuelven de forma centralizada mediante los filtros de `apps/core/templatetags/formato.py`. Los templates no asignan colores distintos al mismo estado.

### Sistema visual (1.3.8)

Reglas para que lo urgente se lea primero y el resto no compita. Conviene repetirlas en las pantallas nuevas.

- **Variante calma del estado técnico (`.status-calm`).** «Al día» (punto verde), «Sin registro» y «Datos insuficientes» (punto gris) se dibujan como texto apagado con el punto de color, sin borde ni fondo. Solo «Vencido» (rojo) y «Próximo» (ámbar) quedan como carteles destacados. La clase se asigna en un solo lugar, el filtro `mantenimiento_badge` de `apps/core/templatetags/formato.py`; los templates no la agregan a mano. Los estados de seguimiento (Pendiente, Contactado, etc.) no cambian. El color nunca es la única pista: el texto del estado siempre está.
- **Tamaños de botón por nivel.** Las acciones del encabezado de página usan el tamaño normal (sin `btn-lg`); las del encabezado de una sección, `btn-sm`. Solo los formularios y el login pueden usar `btn-lg`, porque ahí el botón es la acción principal de toda la pantalla.
- **`.section-icon` solo donde identifica opciones.** El cuadradito con ícono se mantiene en Exportaciones, la guía, la configuración y el formulario de reglas, donde distingue entre varias opciones parecidas. Las fichas de cliente y de moto ya no lo llevan en los títulos de sección: el título alcanza.
- **Sin brillos.** No hay resplandores azules (ni en el «+» de la barra del celular ni en el indicador del menú lateral): se usan las sombras neutras del sistema. El azul se reserva para el botón principal.
- **Placeholder con contraste.** El texto de ayuda de los campos cumple 4.5:1: `#5f6e86` en claro (5.17:1 sobre blanco y 4.69:1 sobre el fondo del buscador); en oscuro ya cumplía.
- **Marca y versión.** El menú lateral no repite la marca en el pie (sin la tarjeta «MotoService · Taller de motos»): queda «Salir». La versión, abajo a la derecha, es texto chico y apagado, sin chip.
- **Historial de la ficha de moto.** Se toca la visita para abrir el servicio (ya no hay «Ver detalle»). En el celular no se repiten las etiquetas y el kilometraje y el precio van en una línea («km · precio»).
- **Fuera de alcance.** El contador de alertas en la barra superior quedó afuera: pediría consultas de estado técnico en cada request.

## Bootstrap y HTMX propios

Bootstrap y HTMX se sirven desde `static/vendor/`, no desde un CDN. Así ningún script de un tercero corre con la sesión de un taller que guarda datos personales de clientes, la aplicación no depende de que un CDN esté disponible, WhiteNoise los sirve con hash y caché inmutable y el service worker los precarga.

| Archivo | Versión | Origen | SHA-384 del archivo original | Licencia |
| --- | --- | --- | --- | --- |
| `vendor/bootstrap/bootstrap.min.css` | 5.3.3 | `cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css` | `sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH` | MIT |
| `vendor/bootstrap/bootstrap.bundle.min.js` | 5.3.3 | `cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js` | `sha384-YvpcrYf0tY3lHB60NNkmXc5s9fDVZLESaAA55NDzOxhy9GkcIdslK1eN7N6jIeHz` | MIT |
| `vendor/htmx/htmx.min.js` | 1.9.12 | `unpkg.com/htmx.org@1.9.12/dist/htmx.min.js` | `sha384-ujb1lZYygJmzgSwoxRggbCHcjc0rB2XoQrxeTUQyRjrOnlCoYta87iKBWq3EsdM2` | 0BSD |

Cada librería lleva su `LICENSE` en su carpeta, y el inventario completo de terceros (incluidas las dependencias de Python) está en [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md). Los hashes coinciden con el SRI que publican los proyectos (Bootstrap: `hugo.yml` del tag `v5.3.3`; HTMX: la documentación de la versión 1.x) y los archivos son idénticos, byte a byte, a los del paquete publicado en npm.

A los dos archivos de Bootstrap se les quitó **únicamente la última línea** (`sourceMappingURL`): con `ManifestStaticFilesStorage`, Django exige que exista el `.map` que un archivo cite y `collectstatic` falla si falta.

Para actualizar una versión: descargar el archivo nuevo, comparar su SHA-384 con el publicado oficialmente, quitar esa línea final, actualizar la tabla y correr `collectstatic` con los settings de producción. `RecursosPropiosTests` falla si vuelve a aparecer un CDN o un `sourceMappingURL`.

## Navegación responsive

En escritorio se muestra una sidebar fija con las áreas principales y una topbar con búsqueda global y contexto de sesión. Mi cuenta está disponible para todas las personas autenticadas; Usuarios y Exportaciones aparecen solo para Propietarios, igual que los accesos a la configuración de reglas de mantenimiento (pestaña «Configuración», «Configurar reglas» y el aviso de «sin reglas»: un Usuario ve en su lugar «Pedile al Propietario que configure las reglas»). En tablet y móvil, hasta 991 px, la sidebar desaparece y se reemplaza por una navegación inferior con Inicio, Clientes, la acción central Nuevo servicio, Motos y Más. “Más” abre un offcanvas Bootstrap con Mi cuenta, Usuarios y Exportaciones cuando corresponde, Servicios, Mantenimientos, reglas (solo Propietario), búsqueda y cierre de sesión.

La topbar muestra el nombre completo de la persona o, si no lo cargó, su username. El avatar usa las iniciales de nombre y apellido (máximo dos, en mayúscula y normalizadas para tildes) mediante el filtro `iniciales_usuario` de `formato.py`; sin nombre usa la inicial del username. El hint de la búsqueda global llega del servidor como “Ctrl K” y `app.js` lo cambia a “⌘K” en Mac y iOS.

La búsqueda global (`/buscar/`) muestra hasta 8 clientes activos, 8 motos activas y 8 servicios de cualquier estado. Los servicios se encuentran por patente, marca o modelo de la moto, cliente, teléfono, mantenimientos realizados, trabajos adicionales y observaciones, con la misma lógica de `Servicio.objects.buscar()` que usa el listado de servicios.

La tira de indicadores de Inicio usa tres columnas en escritorio y en el celular (en el celular, más compacta y con etiquetas cortas). Las filas de servicios, mantenimientos e historial pasan progresivamente a dos columnas y luego a cards verticales. Los formularios agrupan campos por tarea y la selección de mantenimientos usa controles táctiles completos. La casilla «Otro» de Nuevo servicio es solo de formulario (no es un tipo del catálogo): al marcarla, «Otros trabajos realizados» pasa a ser obligatorio (asterisco y `aria-required` desde `app.js`, con la validación real en el servidor) y no se marca sola al escribir.

## Motos sin fotos

Las motos no tienen foto ni ilustración genérica: en dashboard, listados, ficha, contexto de servicio y paneles de seguimiento se identifican con marca, modelo y patente (`plate-chip`), acompañados del icono `moto-solid` cuando hace falta (`.moto-identity`). No hay modelos para fotos, almacenamiento media, logos de fabricantes, scraping ni solicitudes a servicios externos.

El brand mark de MotoService vive en `static/icons/motoservice-mark.png`. La interfaz carga una variante optimizada de 96 px y favicon/PWA usan derivados del mismo master. Los iconos oficiales `moto-solid` y `service-gear` forman parte del sprite `static/icons/ui.svg`, heredan `currentColor` y mantienen el mismo viewBox. Cada uno conserva una sola geometría para navegación, KPIs, hero, botones y estados vacíos; el tamaño y la opacidad cambian únicamente mediante CSS.

## Modo oscuro

Hay tres modos: **Automático** (sigue `prefers-color-scheme` del dispositivo y cambia en vivo si el sistema cambia), **Claro** y **Oscuro**. Se eligen en Mi cuenta → Apariencia y en el menú “Más” de móvil. La preferencia se guarda en `localStorage` (`motoservice-tema`) del navegador, no en la base: cada dispositivo puede tener la suya. Todo acceso a `localStorage` está en `try/catch`; si el almacenamiento está bloqueado, se usa Automático. Sin JavaScript el selector queda oculto y la app se ve en claro.

Un script inline mínimo en el `<head>` de `base.html`, antes del CSS, lee la preferencia y pone en `<html>`:

- `data-theme="light|dark"` cuando el modo está forzado (en Automático no está), y
- `data-bs-theme="light|dark"` siempre, con el tema resuelto.

`data-bs-theme` es el atributo que Bootstrap 5.3 usa para modales, offcanvas, dropdowns, formularios, accordion y alerts, y es también el único selector del tema en `tokens.css`. Así no hay un cuadro con el tema equivocado ni dos fuentes de verdad. `app.js` aplica los cambios del selector, sincroniza los dos selectores de la página, sigue los cambios del sistema en Automático y fuerza el `theme-color` cuando el modo está forzado. Durante el cambio agrega `.theme-switching`, que anula las transiciones (`!important` necesario), así los colores nunca se animan, con o sin `prefers-reduced-motion`.

`<meta name="color-scheme" content="light dark">` y dos `<meta name="theme-color">` con media query (`#075ee5` claro, `#0b1220` oscuro) ajustan los controles nativos y la barra del navegador. El manifest de la PWA conserva el color claro.

### Paleta

El tema oscuro sólo redefine tokens en `:root[data-bs-theme="dark"]`; ninguna regla de componentes o páginas depende del tema. Cada estado tiene tokens separados por rol, porque en oscuro un mismo azul no puede servir a la vez como texto sobre fondo oscuro y como fondo de texto blanco:

| Rol | Tokens | Claro | Oscuro |
| --- | --- | --- | --- |
| Fondo de página / cards / terciario | `--surface-secondary`, `--surface`, `--surface-tertiary` | `#f5f8fc` / `#ffffff` / `#edf3fa` | `#0b1220` / `#131d2e` / `#1b2840` |
| Títulos / texto / texto suave / secundario | `--color-ink`, `--color-text`, `--color-text-soft`, `--color-muted` | `#10213e` / `#263a59` / `#46607f` / `#5d6f8b` | `#eef3fb` / `#cdd8e8` / `#a9b8cf` / `#93a5c0` |
| Bordes decorativos / de controles / de acento | `--border-color`, `--border-strong`, `--border-accent` | `#dce6f2` / `#c9d7e8` / `#b9d2f5` | `#26364f` / `#5f7597` / `#3f6fb5` |
| Acento para texto, iconos y bordes | `--color-primary`, `--color-danger`, `--color-warning`, `--color-success`, `--color-info`, `--color-purple` | tonos saturados | tonos claros (`#7cb2ff`, `#ff7a8a`, …) |
| Texto de badges / fondo / borde | `--color-*-strong`, `--color-*-soft`, `--color-*-border` | texto oscuro sobre fondo pastel | texto claro sobre fondo oscuro teñido |
| Rellenos con texto blanco | `--color-primary-fill`, `--color-success-fill`, `--color-danger-fill`, `--color-warning-fill`, `--color-on-fill` | `#075ee5`, `#087a48`, `#c21f34`, `#a85b00` | `#2563d9`, `#087a48`, `#c21f34`, `#a85b00` |

Las sombras pasan a negro con más opacidad, el anillo de foco (`--focus-ring`) se aclara y el resplandor del fondo (`--page-glow`) se ajusta. Las barras translúcidas (sidebar, topbar, navegación inferior) usan `color-mix()` sobre `--surface`.

Quedan con colores fijos, porque ya son superficies oscuras de marca y se leen igual en ambos temas: el hero del dashboard, el panel azul del login, el botón central de la navegación móvil y el bloque de comandos de backup.

Los iconos SVG heredan `currentColor` y siguen al texto. Las capturas WebP de la guía siguen claras, pero `--screenshot-border` usa el borde fuerte para separarlas del fondo.

Las páginas autocontenidas (errores 4xx/5xx y offline) no cargan el CSS ni el JavaScript de la app: siguen el tema del sistema con una media query en sus estilos inline.

### Contraste

`scripts/verificar_contraste.py` calcula el contraste WCAG de 42 pares token/fondo en los dos temas: 4.5:1 para texto y 3:1 para bordes de controles, bordes de badges e iconos. Un test lo ejecuta en la suite y otro exige que cada token de color claro tenga su valor oscuro. El tema oscuro cumple todos los pares. En claro quedan seis excepciones documentadas en el script: los bordes pastel de los badges, que acompañan una etiqueta con texto. El borde de inputs (`--border-strong`) ya cumple 3:1 en los dos temas. El script también verifica el riel lateral, la pastilla activa y la patente.

Para esta entrega se ajustaron tres valores del tema claro por contraste:

- `--color-muted` pasó de `#687b98` (4.3:1 sobre blanco) a `#5d6f8b`.
- El botón de WhatsApp (`.btn-success`) usa `#087a48` (5.4:1 con texto blanco en lugar de 3.5:1).
- Seis grises intermedios casi iguales (`#36516f`, `#415b7b`, `#43566f`, `#526986`, `#53657d`, `#5140ad`) se unificaron en `--color-text-soft` o en el texto de badge correspondiente.

## Interacción, accesibilidad y movimiento

### Movimiento

Un solo idioma, definido en `tokens.css` y `components.css`: curvas de salida fuertes (`--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`), entradas desde un estado casi visible, salidas más rápidas que las entradas y nada de `ease-in`. Las acciones que se repiten decenas de veces por día casi no se animan; las raras pueden lucirse.

**Duraciones.** Cuatro tokens de `tokens.css` ordenan casi todo el movimiento:

| Token | Valor | Dónde se usa |
| --- | --- | --- |
| `--dur-press` | 140 ms | Apretar (`:active`): botones `.btn`, celdas de indicadores, tarjetas, tarjetas de casillas, filtros, paginación, topbar y navegación móvil. La escala va de .94 (navegación móvil) a .985 (tarjetas y casillas); .97 en botones y filtros, .98 en celdas. |
| `--dur-hover` | 200 ms | Hover: elevación con `translate` (tarjetas, celdas, botón primario), avance de la patente y el estado en «Últimos servicios», menú «Contactar» (`menu-in`), giro de la flecha del acordeón y trazo del tilde de las casillas al marcar. |
| `--dur-enter` | 240 ms | Entradas: modal (desde escala .96), toast, offcanvas, `.stagger` (`fila-entra`), indicador del riel y de la barra móvil, destello de «Hacerlo hoy». |
| `--dur-exit` | 160 ms | Salidas: modal, toast y borrado del tilde de las casillas; también los fundidos de Bootstrap en movimiento reducido. |
| `--transition-fast` | 150 ms | Se conserva: fondo, color y borde, flecha de «Volver», sugerencias del buscador de moto, barra de carga y Próximos cambios (desenfoque más opacidad mientras HTMX recalcula). |
| `--transition-normal` | 220 ms | Se conserva: altura del acordeón, que anima Bootstrap con `.collapsing`. |

Las curvas son `--ease-out` (casi todo), `--ease-drawer` (offcanvas) y `--ease-in-out` (solo el bucle de la barra de carga). Tres duraciones quedan fuera de la escala a propósito: el medidor de la ficha de la moto (450 ms, solo `.maintenance-state-meter`; en Inicio y Alertas aparece lleno), el tilde de «Todo al día» (300 ms, una sola vez, `trazo-tilde`) y la transición de página (salida del contenido 110 ms, `::view-transition-new(contenido)` 200 ms, riel y barra superior 180 ms).

**Reglas.**

1. Las interacciones (hover, `:active`, menús, toast, modal) usan las propiedades individuales `translate` y `scale`: siguen en el compositor, se combinan con el `transform` en línea de Popper y se apagan con una sola regla en movimiento reducido. `transform` queda para posiciones fijas, el offcanvas de Bootstrap, el enlace «saltar al contenido», el medidor y los `@keyframes` de entrada o de bucle (`fila-entra`, `vista-entra`, `placa-entra`, `loading-bar`).
2. En el CSS propio, ninguna transición ni hover anima `box-shadow`: la sombra de elevación vive en un pseudo-elemento (`::after`; en `.btn-primary`, `::before`) y solo cambia su `opacity`. La única excepción es `punto-vivo`, el bucle del punto del estado vencido. (El CSS de Bootstrap conserva sus propias transiciones de foco.)
3. Nunca `transition: all`: cada transición nombra sus propiedades. Un test lo exige.
4. Todo `:hover` que cambia algo va dentro de `@media (hover: hover) and (pointer: fine)`; solo `.nav-pills .nav-link.active:hover`, `.filter-chip.active:hover` y `.pagination-link.active:hover` quedan afuera, y únicamente conservan el color del estado activo. En celular se usa `:active` con `-webkit-tap-highlight-color: transparent`, y `app.js` registra un `touchstart` vacío para que iOS aplique `:active`.
5. La elevación no mueve a nadie: usa `translate` más `z-index`. Las tarjetas y las celdas llevan `isolation: isolate` para que el hover no cree un contexto de apilamiento, lo que dispararía un layout chico.
6. Las casillas de mantenimientos y «Otro» se dibujan con CSS propio (`appearance: none`, relleno `--color-primary-fill`) y no usan `form-check-input` (lo quita `apps/servicios/forms.py`). El tilde es un SVG `.casilla-tilde` que se traza con `stroke-dashoffset` (`pathLength="1"`).
7. La única propiedad de layout que se anima es la altura del acordeón, y la anima Bootstrap.

**Páginas, listas, contadores y medidor.**

- **Transiciones entre páginas** con `@view-transition { navigation: auto; }` (Chrome/Edge 126+, Safari 18.2+; en Firefox la navegación es la de siempre). El riel y la barra superior quedan quietos, el contenido entra subiendo con un desenfoque breve y **el indicador del menú se desliza** de la sección anterior a la nueva (`view-transition-name: indicador-riel` en la pastilla activa; `indicador-movil` en la barra inferior). La pastilla viaja en modo pantalla para no tapar el texto.
- **Listas escalonadas** (`.stagger` con `--i` por fila): cada fila entra en 240 ms y 25 ms después de la anterior, hasta la sexta (las demás entran con ella). Se usan en Inicio, Alertas, clientes, motos, servicios y la ficha. La animación usa `fill-mode: backwards`, así nunca fija transformaciones (los offcanvas siguen deslizándose normal). Paginar, filtrar o actuar en una lista por HTMX no escalona: `app.js` pone la clase `sin-escalonado` en `<html>` desde `htmx:beforeSwap` y una carga completa la vuelve a habilitar.
- **Indicadores que cuentan** (`data-contar`, en `app.js`): los números de Inicio suben desde cero solo la primera vez de cada sesión (`sessionStorage`, clave `motoservice:indicadores-contados`, dentro de `try/catch`: si el almacenamiento está bloqueado, cuentan siempre). El valor real ya está en el HTML.
- **Medidor** que se llena desde cero al aparecer (`@starting-style`), solo en la ficha de la moto.

**Excepciones a «nada pasa de 300 ms».**

- Login: `placa-entra` (900 ms, con 120 ms de demora) y la entrada de `.login-shell` (520 ms).
- El medidor de la ficha de la moto (450 ms).
- Los contadores de Inicio (hasta 900 ms, una vez por sesión).
- Los dos bucles de estado: la barra de carga (900 ms) y el punto vivo del estado vencido (2,2 s).

**Movimiento reducido** (`@media (prefers-reduced-motion: reduce)` en `responsive.css`):

- `translate` y `scale` quedan en `none` y se anulan las demoras de animación, así que no hay escalonado.
- `transition-property` se limita a `opacity`, `color`, `background-color` y `border-color`: sin movimiento, sin desenfoque y sin trazo.
- Los `@keyframes` de entrada se redefinen solo con opacidad (fundidos cortos) y los dos bucles quedan quietos. Un test (`MovimientoTests`) exige que cada `@keyframes` que mueva algo esté cubierto en ese bloque.
- `.collapsing` queda sin transición: con la propiedad restringida a opacidad, el `transitionend` de la altura nunca llegaría y Bootstrap esperaría de más.
- Los `.fade` de Bootstrap (modal, toast, fondo) se restituyen solo con opacidad: entran en `--dur-enter` y salen en `--dur-exit`.
- No hay transición entre páginas (`@view-transition` solo se declara con `no-preference`), los contadores no cuentan y Próximos cambios se atenúa sin desenfocar.

La interfaz conserva foco visible, labels asociados, enlace para saltar al contenido, regiones `aria-live`, textos accesibles para acciones de icono y destinos táctiles de al menos 44 px en las acciones principales. El contraste se apoya en texto oscuro y fondos suaves; el color no es la única identificación porque cada badge mantiene su etiqueta.

Las acciones con consecuencias (archivar cliente o moto, cancelar servicio, desactivar tipo de mantenimiento, marcar no interesado, desactivar usuario y reenviar invitación) usan un único modal Bootstrap, `templates/shared/confirm_modal.html`, incluido sólo en el shell autenticado. Cada form declara `data-confirm-message` (obligatorio, explica la consecuencia y si se puede deshacer) y opcionalmente `data-confirm-title`, `data-confirm-button` y `data-confirm-tone` (`danger` por defecto, `warning` o `primary`). Los tonos `danger` y `warning` usan `--color-danger-strong` y `--color-warning-strong` para que el texto blanco tenga contraste AA. `app.js` frena el submit en fase de captura (antes que HTMX), abre el modal y, al confirmar, reenvía el mismo form con `requestSubmit(submitter)`, así conserva el nombre y valor del botón y el estado `is-submitting`/`aria-busy`. El foco empieza en “Cancelar” en las acciones destructivas y en el botón de confirmar en las de tono `primary`; Escape, la cruz y el clic afuera cancelan y el foco vuelve al botón original. Los botones miden al menos 44 px. Si Bootstrap no cargó se usa `window.confirm()`, y sin JavaScript el form se envía directo: la autorización y la validación siguen en el backend.

Clientes, motos, servicios y alertas comparten `templates/shared/paginacion.html`: un `nav` con `aria-label`, la página actual marcada con `aria-current="page"`, enlaces Anterior/Siguiente y números de 44 px y el texto “Mostrando X–Y de Z”. En móvil sólo quedan Anterior, la página actual y Siguiente. Cada enlace es un `href` normal que conserva búsqueda y filtros; con HTMX reemplaza únicamente el contenedor de resultados y actualiza la URL. HTMX no guarda historial en `localStorage`, así que volver atrás recarga la página completa desde el servidor.

**Combobox de búsqueda.** Nuevo servicio elige la moto con un combobox en lugar de un `<select>` (`templates/servicios/partials/buscador_moto.html`); el patrón sirve para cualquier relación con muchas opciones:

- Un campo de texto (`role="combobox"`, `aria-controls`, `aria-expanded` y `aria-activedescendant`) más un campo oculto con el id elegido. Las sugerencias son un `listbox` con `role="option"` y hay una región `aria-live` para anunciar cantidades y la moto elegida.
- Las sugerencias llegan por HTMX (`hx-get`, `delay:250ms`, mínimo 2 caracteres) con `hx-sync="this:replace"`, para que una respuesta lenta no pise a una más nueva. La validación sigue en el servidor: el formulario solo acepta motos activas de clientes activos.
- Teclado: ↑/↓ recorren la lista, Enter elige y Esc cierra. Enter siempre hace `preventDefault()` en el campo de búsqueda, así nunca envía el formulario por accidente.
- Sin JavaScript, el campo envía un GET a una página de búsqueda (`/servicios/buscar-motos/`) y cada resultado es un enlace que vuelve al formulario con la elección (`/servicios/nuevo/?moto=<id>`).

**Panel en vivo «Próximos cambios».** Nuevo servicio muestra cuánto falta para cada mantenimiento de la moto elegida y lo recalcula por HTMX al escribir el kilometraje o cambiar la fecha (`/servicios/proximos-cambios/`). Es una región `aria-live="polite"` que anuncia un resumen corto, no cada fila. Cada estado combina texto, ícono y color («Dentro del aviso», «Vencido», «Sin registro previo»), así el color nunca es el único indicador, y los botones «Hacerlo hoy» y «Quitar» miden al menos 44 px. Solo se marca con alerta lo vencido o dentro del aviso; el resto se muestra sin énfasis. Sin JavaScript el panel se renderiza igual en el servidor con el kilometraje registrado de la moto.

## Guía de uso

`/guia/` es un centro de ayuda privado integrado en el shell normal. Está disponible desde la sidebar y desde “Más” en móvil. La portada presenta doce categorías en cards (once para un Usuario, que no ve Exportaciones) y un filtro en JavaScript vanilla sobre títulos, descripciones y palabras clave; sin JavaScript todas las categorías y tutoriales siguen siendo enlaces normales.

Los tutoriales limitan el ancho de lectura, apilan pasos en móvil, reutilizan los badges reales y ofrecen componentes de tip e importante. Las preguntas frecuentes usan el accordion de Bootstrap y muestran las respuestas expandidas mediante `noscript`. Las capturas se cargan únicamente en su tutorial, usan WebP, dimensiones explícitas, `loading="lazy"` y texto alternativo descriptivo. Su procedencia y privacidad se documentan en `docs/guia.md`.

## Usuarios y pantallas de acceso

El listado de usuarios utiliza cards adaptativas en lugar de una tabla horizontal. Cada card muestra identidad, username, email, rol y estado (`Activo`, `Invitación pendiente` o `Inactivo`) y conserva botones táctiles de al menos 44 px. Las acciones de desactivar y reenviar invitación piden confirmación y se envían como formularios POST.

Mi cuenta reutiliza el shell privado y agrupa identidad, rol, perfil y cambio de contraseña. Login, solicitud de recuperación, confirmación y resultado comparten el shell público de acceso. Los campos usan labels reales y `autocomplete` para username, email, contraseña actual y contraseña nueva. Los mensajes públicos de recuperación nunca confirman si un correo existe.

## PWA y privacidad

El manifest ofrece iconos PNG de 192 y 512 px, variantes maskable en ambos tamaños y Apple Touch Icon.

El service worker se sirve en `/service-worker.js` desde una vista de `core` que renderiza `templates/pwa/service-worker.js`, con `Content-Type: application/javascript` y `Cache-Control: no-cache`, sin sesión ni context processors. Como se publica en la raíz, su alcance ya es todo el sitio y no necesita `Service-Worker-Allowed`. La lista de precarga vive en `apps/core/pwa.py` y se resuelve con `static()`, la misma función de `{% static %}`: en producción toma las URLs con hash de `CompressedManifestStaticFilesStorage`. El nombre de caché es `motoservice-<versión>-<hash>`, donde el hash cubre esas URLs, el contenido de cada archivo y los templates de la página offline, así que cambia sólo cuando cambia algo precargado. `activate` borra las cachés anteriores.

Estrategia:

- GET bajo `/static/`: cache-first.
- Navegaciones (`request.mode === "navigate"`): siempre a la red y nunca se guardan. Si la red falla, se responde con la página offline precargada.
- Todo lo demás (POST, HTMX, otros orígenes, cualquier HTML): el service worker no interviene.

`/offline/` es pública, se renderiza sin request y no contiene datos del usuario ni del taller. Reutiliza `error_base.html` (estilos inline y el logo precargado) y ofrece “Reintentar”, un enlace a la misma URL que funciona sin JavaScript.

Las páginas autenticadas y los datos privados, incluidas la guía, Usuarios, Mi cuenta, recuperación de contraseña, exportaciones y las respuestas HTMX, nunca entran en la caché y siempre dependen de la red y del control de acceso de Django.
