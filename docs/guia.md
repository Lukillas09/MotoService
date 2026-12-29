# Guía de uso integrada

La guía vive en templates bajo `templates/guia/`. No utiliza base de datos, modelos, CMS ni servicios externos. Las rutas requieren autenticación y el service worker no almacena el HTML privado. La categoría y los enlaces de Exportaciones se muestran sólo a Propietarios y superusers; un Usuario autenticado que intenta abrir directamente ese tutorial recibe HTTP 403. La categoría “Usuarios y acceso” explica roles, invitaciones, Mi cuenta, recuperación y desactivación sin necesitar capturas adicionales.

## Temas

Los temas se declaran en `apps/core/guia.py` (`TEMAS`) y cada uno tiene su template en `templates/guia/temas/`. Las acciones que sólo puede hacer el Propietario van dentro de `{% if es_propietario_actual %}`; el Usuario ve una línea que le dice a quién pedírselo. Los `id` usados como ancla (por la FAQ o por los enlaces de la aplicación) quedan fuera de esos bloques.

## Capturas

Las diez se tomaron el 29/12/2026 sobre la versión 1.3.8, desde la aplicación real ejecutada localmente contra una base SQLite temporal y aislada. Todas comparten los mismos datos ficticios:

- usuario `Operador Demo` (Propietario) y taller `Taller Ejemplo`;
- siete clientes inventados (por ejemplo «Ramón Acosta», «Marcela Ríos» y «Sofía Benítez»), con teléfonos que no existen (`260 555-11xx`);
- patentes ficticias (`A123BCD`, `AB123CD`, `AD789GH`…);
- reglas con intervalos en Cambio de aceite, Filtro de aceite, Bujías, Cadena / transmisión y Líquido de freno;
- servicios finalizados antiguos y uno abierto, una alerta pospuesta y otra con turno, para que haya alertas, medidor, «en espera» y «En el taller»;
- los formularios Nuevo cliente (`Cliente Demo`) y Nueva moto (`Moto de ejemplo Urbana 150`, `DEMO02`) se muestran completados, sin guardar.

No se usó Supabase ni información del entorno habitual. Antes de incorporarlas se revisaron una por una.

Método: Playwright con Chromium en español, modo claro, área de contenido de 1120 px (ventana de 1368 px sin barra de desplazamiento), recorte de 1120×872 desde debajo de la barra superior y conversión a WebP. `08-seguimiento.webp` es el panel lateral, de 496×1000.

Assets:

- `01-dashboard.webp`: Inicio, indicadores y Requieren atención con el medidor;
- `02-clientes-nuevo.webp`: formulario Nuevo cliente;
- `03-moto-nueva.webp`: formulario Nueva moto;
- `04-moto-ficha.webp`: ficha, Registrar servicio y Estado de mantenimientos;
- `05-servicio-nuevo.webp`: Nuevo servicio con Próximos cambios;
- `06-mantenimientos.webp`: alertas, filtros y estado técnico;
- `07-configuracion.webp`: regla de mantenimiento;
- `08-seguimiento.webp`: panel de seguimiento;
- `09-exportaciones.webp`: CSV, Excel y backup;
- `11-selector-tema.webp`: Mi cuenta, selector de tema.

## Capturas del README

Están en `docs/capturas/` y salen de la misma base ficticia: escritorio a 1440×900 y celular a 390×844 con el doble de resolución. No se sirven con la aplicación. Conviene rehacerlas junto con las de la guía cuando cambie la interfaz.

## Captura pendiente

- `10-pwa-ios.webp`: Safari en un iPhone con el menú Compartir y “Agregar a Inicio” resaltado. Debe capturarse en un dispositivo real o simulador confiable, sin mostrar historial, favoritos, cuenta, dominio privado ni datos del taller. Hasta que exista, el template no renderiza ninguna imagen ni deja un recurso roto.

## Actualización

Cada entrada de `apps/core/guia.py` declara el nombre esperado y un texto alternativo. La vista comprueba que el archivo exista antes de ofrecerlo al template. Para reemplazar una captura, se debe conservar el encuadre legible, optimizarla como WebP y volver a revisar que sólo muestre información ficticia. Al cambiar un texto de pantalla, buscalo también en `templates/guia/temas/`.
