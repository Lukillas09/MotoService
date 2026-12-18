# Roadmap

## Fase 0 — Implementada

Base tecnica: Django, settings por entorno, apps iniciales, templates, PWA, deploy preparado y tests minimos.

## Fase 1 — Implementada

Gestión autenticada de clientes y motos: modelos, relación protegida, alta, listado, detalle, edición, archivado/restauración y búsqueda responsive con HTMX.

## Fase 2 — Implementada

Servicios e historial del taller: alta y edición transaccional, estados, cancelación sin borrado, kilometraje histórico, trabajos estructurados, filtros y búsqueda, ficha completa e historial por moto.

## Fase 3 — Implementada

Reglas configurables por meses y kilómetros, cálculo centralizado de estados, alertas operativas con filtros y HTMX, conteos y prioridades en dashboard, estado completo en la ficha de moto e interfaz para administrar el catálogo sin borrado físico.

## Fase 4 — Implementada

Seguimiento humano separado de las alertas técnicas: estados por ciclo y propietario, historial de eventos, contacto explícito, posposición, turno acordado, no interesado y reapertura. Incluye cola operativa derivada sin cron, integración manual con WhatsApp mediante `wa.me`, filtros y HTMX, dashboard y ficha de moto, administración, constraints, transacciones atómicas y tests de ciclo y propietario.

## Fase 4.1 — Implementada

Saneamiento y preparación para producción: auditoría de dominio, autenticación, URLs, consultas, dependencias, PWA y documentación; configuración moderna de estáticos con WhiteNoise; validación estricta de secretos; páginas de error seguras y pruebas de regresión. No requirió cambios de modelos ni migraciones.

## Fase 5 — Implementada

Exportaciones autenticadas de datos operativos en CSV y Excel, con protección de datos históricos, fórmulas y caché. Incluye backup manual recuperable del schema PostgreSQL mediante `pg_dump`, validación con `pg_restore`, checksum SHA-256 y documentación de restauración segura.

## Fase 6 — Implementada

Rediseño final UX/UI responsive: sistema visual con tokens y estados consistentes, shell de escritorio con sidebar y topbar, navegación inferior móvil, dashboard operativo, fichas y listados adaptativos, formularios táctiles, panel lateral de seguimiento y timeline. Incluye representación propia de motos sin fotografías, accesibilidad y movimiento reducido, estados vacíos, feedback HTMX, login y páginas de error renovadas, además del cierre PWA con iconos PNG/maskable y caché estática sin datos privados.

## Mejora post-lanzamiento — Guía de uso — Implementada

Centro de ayuda autenticado con diez categorías, búsqueda local, pasos reutilizables, tips, avisos importantes, FAQ accesible, navegación desktop/mobile y ayuda contextual en reglas, seguimiento y exportaciones. El contenido se versiona con el código y no agrega modelos, CMS ni dependencias.

## Mejora post-lanzamiento — Usuarios y recuperación — Implementada

Gestión privada sobre Django Auth sin Custom User Model: roles Propietario/Usuario, alta por invitación, contraseña elegida por cada persona, recuperación por email, Mi cuenta, cambio de contraseña, desactivación/reactivación y protección del último Propietario y de superusers. Incluye backend de email por entorno y Brevo mediante su SDK oficial y API HTTPS en producción, respuesta antienumeración, navegación responsive, guía y tests de seguridad. No agrega tablas ni registro público.

## Patch v1.0.2 — Integridad previa a entrega — Implementado

Refuerzo sin migraciones del historial de mantenimiento y contacto: la edición de servicios ya no puede quitar ciclos con seguimiento, seguimientos y eventos quedan en modo consulta dentro del admin, la edición normal de motos impide reducir el kilometraje conocido y todo HTML autenticado recibe una política privada sin almacenamiento en navegador. Incluye validación transaccional y pruebas de regresión.

## Release v1.1.0 — Licencia propietaria y versión — Implementado

Reescritura de `LICENSE` (código, diseño de interfaz y de experiencia de uso, estructura de datos, documentación, nombre y logo; sin licencia implícita por ser un repositorio público), `THIRD_PARTY_NOTICES.md` con los componentes de terceros y la nota sobre los recursos gráficos generados con IA, y plantilla de acuerdo de uso para el taller en `docs/licencia-cliente.md`. Aviso discreto de titularidad en el login y en la Guía. Versión 1.1.0: reúne los cambios desde v1.0.2 (seguridad y cierre de la Data API de Supabase, restricciones en la base, búsqueda y permisos, rediseño visual, modo oscuro y service worker). Este cambio no agrega migraciones ni dependencias (`requirements.txt` no cambió desde v1.0.2); las migraciones del período (extensión `unaccent`, unicidad del email, límite de autenticación y restricciones de la base) se aplican con `migrate` al arrancar en Render.

## Mejora técnica Fase 1 — Seguridad, integridad y concurrencia — Implementada

Rate limiting persistente para login y recuperación, unicidad definitiva del email normalizado en PostgreSQL, orden explícito de locks entre Cliente, Moto, Servicio, Mantenimiento y Seguimiento, y exportaciones completas limitadas a Propietarios. No agrega Redis, workers, servicios externos ni dependencias.

## Mejora técnica Fase 2 — Listados, CI, logging y arranque robusto — Implementada

Paginación accesible y compartida en clientes, motos, servicios y alertas (`LISTADO_POR_PAGINA`, filtros conservados, fallback sin JavaScript y reemplazo parcial con HTMX), con orden determinístico por PK. CI en GitHub Actions sobre `postgres:17` que ejecuta también los tests de concurrencia antes omitidos. `LOGGING` a stdout con `LOG_LEVEL`, sin datos sensibles. Migración del hosting a Render free con Blueprint `render.yaml` (`collectstatic` en build; `verificar_base` y `migrate` al arrancar), Gunicorn configurable, healthcheck público `/healthz/` mantenido despierto con un ping externo cada 10 minutos, Supabase vía pooler en modo Session e IP del rate limiting configurable (`CF-Connecting-IP` por defecto). No agrega Redis, workers, servicios externos ni dependencias.

## Mejora UX — Prioridad media — Implementada

Service worker renderizado por Django con precarga de las URLs con hash del manifiesto, nombre de caché derivado de versión y contenido, navegaciones siempre a la red y página `/offline/` pública como respaldo sin conexión. Modal de confirmación propio y accesible en lugar de `window.confirm()`, con textos que explican cada consecuencia. Búsqueda global que incluye servicios, avatares con iniciales de nombre y apellido, nombre de usuario como respaldo en la topbar y atajo ⌘K en Mac. CSS dividido por responsabilidad sin build step y con diez `!important` menos, verificado píxel a píxel. Modo oscuro con tres modos (Automático, Claro, Oscuro), paleta por tokens verificada con `scripts/verificar_contraste.py` y Bootstrap sincronizado mediante `data-bs-theme`. No agrega dependencias, frameworks ni build steps.

## Mejora UX — Buscador de moto en Nuevo servicio — Implementada

El selector de moto de Nuevo servicio se reemplazó por un buscador con sugerencias (combobox) que encuentra por patente (con o sin guion, espacios y mayúsculas), cliente, marca, modelo y teléfono, con hasta 8 resultados agrupados por cliente, un acceso a Agregar moto cuando el cliente no tiene motos activas y accesos a Nuevo cliente y Nueva moto cuando no hay coincidencias. Es accesible (patrón combobox de ARIA, teclado y destinos de 44 px), conserva la validación en el servidor (solo motos activas de clientes activos) y tiene una alternativa sin JavaScript (`/servicios/buscar-motos/`). Se publica como versión 1.2.0; no agrega migraciones ni dependencias.

## Mejora UX — Casilla «Otro» en Nuevo servicio — Implementada

Nuevo servicio suma la casilla «Otro» a «Mantenimientos realizados» para reparaciones y trabajos que no están en el catálogo: al marcarla hay que contar qué se hizo en «Otros trabajos realizados» (error junto al campo si queda vacío), el texto se guarda aunque la casilla no esté marcada y al editar la casilla aparece marcada si ya hay texto. El trabajo se muestra como «Otro: …» junto a los tipos en listados de servicios, ficha de la moto, dashboard y búsqueda. Es solo de formulario: no es un tipo del catálogo, así que no reinicia ciclos ni genera alertas, y no agrega migraciones ni dependencias.

## Mejora UX — Próximos cambios en Nuevo servicio — Implementada

Nuevo servicio suma el panel «Próximos cambios»: al elegir la moto y mientras se escribe el kilometraje (o se cambia la fecha) se recalcula en vivo cuánto falta, en kilómetros o días, para cada mantenimiento de la moto, a través del endpoint `servicios:proximos_cambios` (`/servicios/proximos-cambios/`). Usa el kilometraje escrito o el registrado, nunca uno estimado: si el escrito es menor al registrado se toma el registrado. Cada fila muestra lo que falta aunque esté lejos, y solo lo vencido o dentro del aviso se marca con alerta (color, ícono y texto «Dentro del aviso» o «Vencido»); lo que nunca se hizo dice «Sin registro previo». En esas filas, «Hacerlo hoy» marca el trabajo en «Mantenimientos realizados» y pasa a «Quitar». Los mantenimientos sin intervalo no se calculan y se listan al final, y solo el Propietario ve el enlace «Configurar reglas». La moto elegida se muestra en una única tarjeta (patente, marca y modelo, propietario actual, último kilometraje y «Cambiar») y, al guardar, el aviso resume lo que quedó pendiente y lo próximo. La edición de servicios no cambia. Se publica como versión 1.3.0; no agrega migraciones ni dependencias.

## Mejora técnica — Endurecimiento de cabeceras, fuera de buscadores y vista previa del link — Implementada

Content-Security-Policy sin scripts en línea (`CSP_MODO`: `enforce`, `report-only` u `off`), Permissions-Policy y HSTS de un año en `render.yaml`. La app pide no ser indexada con `/robots.txt`, `X-Robots-Tag` y meta robots, y las páginas de acceso declaran Open Graph para la vista previa al compartir el link. Dependabot revisa cada semana las dependencias de Python y las acciones de GitHub. En «Próximos cambios», cuando un límite ya venció no se muestra el que todavía falta. Se publica como versión 1.3.1; no agrega migraciones ni dependencias.

## Guía de uso actualizada a v1.3.2 — Implementada

La guía se reescribió contra las pantallas actuales: inicio «Hoy en el taller» y medidor, búsqueda y atajos, tema claro/oscuro, listados, confirmaciones, sin conexión, Próximos cambios, roles y exportaciones. Suma los temas «Primer día con MotoService» y «Búsqueda, atajos y apariencia», preguntas frecuentes nuevas y capturas rehechas; queda pendiente la captura de iPhone. No agrega migraciones ni dependencias.

## Mejora UX — Animaciones pulidas — Implementada

El movimiento de la interfaz se ordenó con cuatro tokens de duración (`--dur-press`, `--dur-hover`, `--dur-enter` y `--dur-exit`) y una regla simple: apretar es lo más rápido, entrar dura más que salir. Las celdas de indicadores, las tarjetas y el botón principal se elevan al pasar el cursor y todos se hunden al apretar (`:active`) sin animar `box-shadow` ni empujar a los vecinos, y las casillas de mantenimientos y «Otro» trazan un tilde animado al marcarse. Las entradas y salidas (modal, toast, listas escalonadas) son más cortas, y los contadores de Inicio cuentan solo la primera vez de cada sesión. Con movimiento reducido las entradas pasan a fundidos de opacidad y los bucles quedan quietos. Se publica como versión 1.3.3; no agrega migraciones ni dependencias.

## Mejora UX — Inicio en el celular — Implementada

Inicio «Hoy en el taller» se simplificó y se compactó en el celular. La tira de indicadores pasó de cinco a tres («Mantenimientos vencidos», «Próximos mantenimientos» y «En el taller»; Clientes y Motos ya están en la navegación) y en el celular queda en una sola fila con etiquetas cortas («Vencidos», «Próximos», «En el taller»). El cartel de «Requieren atención» dice «N por resolver» (antes «N ahora») y, si hay alertas pospuestas, con turno o no interesadas, aparece debajo la línea «M en espera» con un enlace a Alertas (`ResumenSeguimientos.en_espera`): por resolver más en espera da los vencidos y próximos de la tira. En el celular se oculta el saludo (queda la fecha), Inicio no repite la lupa de la barra superior porque ya tiene su buscador, y en «Últimos servicios» la patente va al lado del modelo; debajo de 576 px se oculta la columna del estado y los servicios no finalizados muestran la palabra del estado en la línea del cliente. La guía (Inicio: Hoy en el taller y Búsqueda) y la captura `01-dashboard.webp` se actualizaron. Se publica como versión 1.3.4; no agrega migraciones ni dependencias.

## Mejora UX — Inicio en el celular, adaptación — Implementada

Segunda pasada sobre Inicio en el celular, con foco en el pulgar. El «+» de la barra inferior ahora muestra la palabra «Servicio» debajo (el nombre accesible pasa a ser «Nuevo servicio»), a la altura de las etiquetas de los otros ítems. En «Requieren atención», toda la zona de patente, moto y cliente de cada fila es un enlace a la ficha de la moto (antes solo el título) y solo esa zona reacciona al toque: WhatsApp y Seguimiento ya no oscurecen la fila. El cartel «N por resolver» pasó al lado del título, en escritorio y en celular; hasta 575 px se oculta el subtítulo «Lo que hay que resolver, lo más urgente primero.» y la línea «en espera» queda debajo del título. En el celular, los badges de cada alerta (estado técnico y de seguimiento) van juntos en su propia línea bajo el nombre del mantenimiento, los íconos de la barra superior pasan a 44 px y se redujeron algunos márgenes para que la primera alerta, con su botón de WhatsApp, entre en la primera pantalla también a 360×740. La guía (Inicio: Hoy en el taller y Servicios) y la captura `01-dashboard.webp` (retomada el 18/12/2026 con los mismos datos ficticios) se actualizaron. Se publica como versión 1.3.5; no agrega migraciones ni dependencias.

## Mejora UX — Listas y fichas — Implementada

Las listas y las fichas de Clientes, Motos, Servicios y Alertas se simplificaron para que se vea solo lo que importa y se toque directo lo que se quiere abrir. En la lista de clientes se toca la tarjeta (el nombre) para abrir la ficha: ya no hay «Ver cliente» ni «Editar» (Editar está en la ficha), y quedan «Contactar» y, en archivados, «Restaurar». La lista de servicios pasó a una sola lista con filas: se toca la fila para abrir el servicio (ya no hay «Ver servicio»), el estado aparece solo si está Abierto o Cancelado y, desde 992 px, un único encabezado nombra las columnas (Fecha, Moto, Cliente, Trabajos, Km/precio y Estado). En Alertas, los filtros de estado técnico y de seguimiento son solo las píldoras; el formulario de abajo tiene Buscar y Mantenimiento y, al buscar, conserva la píldora elegida. Se toca el bloque de la moto (mantenimiento, moto y patente) para abrir su ficha (ya no hay «Ver moto»), WhatsApp y Gestionar quedan como acciones de la tarjeta y el encabezado ya no trae «Configurar reglas»: las reglas se abren desde la pestaña «Configuración» (solo Propietario). La ficha del cliente y la de la moto perdieron el badge «Activo» o «Activa», y «Archivar» pasó a un botón de texto rojo discreto (`.btn-archivar`). «Datos de contacto» e «Información de la moto» muestran solo lo cargado, con un enlace «Completar datos», y cada moto de la ficha del cliente se toca entera para abrir su ficha. La ficha de la moto muestra Año y Kilometraje en la grilla (la patente ya está en el sello), tiene un único encabezado en «Estado de mantenimientos» desde 992 px, muestra el estado de un servicio en el historial solo si no está Finalizado y, en el celular, su botón dice «+ Servicio». En Inicio, «Últimos servicios» también marca el estado solo si el servicio no está Finalizado. La lista de Motos no se tocó en esta versión. La guía, el texto alternativo de las capturas y los patrones de `docs/ui-ux.md` se actualizaron, y `04-moto-ficha.webp` y `06-mantenimientos.webp` se rehicieron (18/12/2026, con los datos ficticios de `01-dashboard.webp`). Se publica como versión 1.3.6; no agrega migraciones ni dependencias.

## Mejora UX — Lista de Motos — Implementada

La lista de Motos adopta el patrón de la versión 1.3.6: se toca la tarjeta (marca y modelo) para abrir la ficha de la moto y ya no hay «Ver moto» ni «Editar» en cada tarjeta (Editar está en la ficha). En las motos archivadas queda «Restaurar», por encima del enlace de la tarjeta. Así las cuatro listas (Clientes, Motos, Servicios y Alertas) se usan igual. La guía de Motos se actualizó. Se publica como versión 1.3.7; no agrega migraciones ni dependencias.

## Mejora UX — Sistema visual — Implementada

Se ordenó la jerarquía visual para que lo urgente se lea primero. En el estado técnico, «Al día», «Sin registro» y «Datos insuficientes» pasaron de carteles con borde a texto apagado con un punto de color (`.status-calm`, asignada en `mantenimiento_badge`); «Vencido» y «Próximo» siguen como carteles rojo y ámbar, y el seguimiento no cambió. Los botones se acomodaron por nivel: el encabezado de página usa el tamaño normal (sin `btn-lg` en Clientes, Motos, Usuarios y Mi cuenta) y el de sección, `btn-sm`. Las fichas de cliente y de moto perdieron los cuadraditos de ícono de los títulos de sección. El menú lateral dejó la tarjeta del pie «MotoService · Taller de motos» (queda «Salir») y la versión es texto chico apagado, sin chip. Se quitaron los brillos azules del «+» de la barra del celular y del indicador del menú lateral, y el texto de ayuda de los campos pasó a `#5f6e86` para cumplir 4.5:1. En el historial de la ficha de la moto se toca la visita para abrir el servicio (ya no hay «Ver detalle») y en el celular se quitaron las etiquetas repetidas. Queda fuera el contador de alertas en la barra superior, por el costo de consultas en cada request. La guía (Motos, Mantenimientos y Seguimiento), `docs/ui-ux.md` y la captura `04-moto-ficha.webp` se actualizaron. Se publica como versión 1.3.8; no agrega migraciones ni dependencias.
