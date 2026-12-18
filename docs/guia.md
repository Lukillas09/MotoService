# Guía de uso integrada

La guía vive en templates bajo `templates/guia/`. No utiliza base de datos, modelos, CMS ni servicios externos. Las rutas requieren autenticación y el service worker no almacena el HTML privado. La categoría y los enlaces de Exportaciones se muestran sólo a Propietarios y superusers; un Usuario autenticado que intenta abrir directamente ese tutorial recibe HTTP 403. La categoría “Usuarios y acceso” explica roles, invitaciones, Mi cuenta, recuperación y desactivación sin necesitar capturas adicionales.

## Temas

Los temas se declaran en `apps/core/guia.py` (`TEMAS`) y cada uno tiene su template en `templates/guia/temas/`. Las acciones que sólo puede hacer el Propietario van dentro de `{% if es_propietario_actual %}`; el Usuario ve una línea que le dice a quién pedírselo. Los `id` usados como ancla (por la FAQ o por los enlaces de la aplicación) quedan fuera de esos bloques.

## Capturas

Se tomaron el 14/12/2026 sobre la versión 1.3.2, desde la aplicación real ejecutada localmente contra una base SQLite temporal y aislada. Datos ficticios:

- usuario `Operador Demo` (Propietario);
- cliente `Cliente Demo`;
- moto `Moto de ejemplo Urbana 150`, patente `DEMO01` (el formulario Nueva moto se muestra completado con `DEMO02`, sin guardar);
- teléfonos, emails y direcciones vacíos;
- reglas con intervalos en Cambio de aceite, Filtro de aceite y Líquido de freno, tres servicios finalizados antiguos y uno abierto, para que haya alertas, medidor y «En el taller».

No se usó Supabase ni información del entorno habitual. Antes de incorporarlas se revisaron una por una.

Método: Playwright con Chromium, modo claro, ventana de 1383 px de ancho (el área de contenido queda de 1120 px), recorte de 1120×872 y conversión a WebP con `canvas`. `08-seguimiento.webp` es el panel lateral, de 496×1000, recortado desde debajo de la barra superior.

`01-dashboard.webp` se volvió a tomar el 17/12/2026 sobre la versión 1.3.4, con el mismo método, porque Inicio cambió (tira de tres indicadores, «por resolver» y «en espera»). Se retomó el 18/12/2026 sobre la versión 1.3.5 (el cartel pasó junto al título y toda la zona de patente, moto y cliente de cada fila es un enlace), con los mismos datos ficticios. Usa otra base SQLite temporal, también con datos ficticios y distintos de los de las demás capturas: usuario `Operador`, seis clientes con nombres inventados (por ejemplo «Ramón Acosta», «Marcela Ríos» y «Sofía Benítez»), patentes ficticias (`A123BCD`, `AB123CD`, `AD789GH`…), sin teléfonos reales y una alerta pospuesta para que se vea la línea «en espera».

`04-moto-ficha.webp` y `06-mantenimientos.webp` se rehicieron el 18/12/2026 para la versión 1.3.6, con el mismo método, porque la ficha de la moto (grilla con Año y Kilometraje, «Archivar» discreto, «Completar datos» en Información de la moto) y las alertas (filtros solo con píldoras, sin «Configurar reglas» en el encabezado, bloque de la moto enlazado) cambiaron. Usan los mismos datos ficticios de la segunda base temporal de `01-dashboard.webp` (por ejemplo, la moto `AB123CD` de «Marcela Ríos» y la alerta de `A123BCD` de «Ramón Acosta»), así que ya no muestran la moto `DEMO01`.

`04-moto-ficha.webp` se rehízo de nuevo el 18/12/2026 para la versión 1.3.8, con el mismo método y los mismos datos ficticios, porque la ficha de la moto cambió (estado técnico en texto con punto, sin cuadraditos de ícono en los títulos de sección, historial que se abre tocando la visita).

Assets:

- `01-dashboard.webp`: Inicio, indicadores y Requieren atención con el medidor (retomada en la 1.3.5);
- `02-clientes-nuevo.webp`: formulario Nuevo cliente;
- `03-moto-nueva.webp`: formulario Nueva moto;
- `04-moto-ficha.webp`: ficha, Registrar servicio y Estado de mantenimientos (retomada en la 1.3.8);
- `05-servicio-nuevo.webp`: Nuevo servicio con Próximos cambios (se conserva la de la versión 1.3.0: la pantalla no cambió);
- `06-mantenimientos.webp`: alertas, filtros y estado técnico (retomada en la 1.3.6);
- `07-configuracion.webp`: regla de mantenimiento;
- `08-seguimiento.webp`: panel de seguimiento;
- `09-exportaciones.webp`: CSV, Excel y backup;
- `11-selector-tema.webp`: Mi cuenta, selector de tema.

## Captura pendiente

- `10-pwa-ios.webp`: Safari en un iPhone con el menú Compartir y “Agregar a Inicio” resaltado. Debe capturarse en un dispositivo real o simulador confiable, sin mostrar historial, favoritos, cuenta, dominio privado ni datos del taller. Hasta que exista, el template no renderiza ninguna imagen ni deja un recurso roto.

## Actualización

Cada entrada de `apps/core/guia.py` declara el nombre esperado y un texto alternativo. La vista comprueba que el archivo exista antes de ofrecerlo al template. Para reemplazar una captura, se debe conservar el encuadre legible, optimizarla como WebP y volver a revisar que sólo muestre información ficticia. Al cambiar un texto de pantalla, buscalo también en `templates/guia/temas/`.
