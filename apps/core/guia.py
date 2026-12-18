"""Índice editorial de la guía; el contenido se mantiene en templates."""

TEMAS = (
    {
        "slug": "primer-dia",
        "titulo": "Primer día con MotoService",
        "descripcion": "El orden para arrancar cuando el taller todavía no cargó nada.",
        "icono": "check",
        "keywords": (
            "empezar comenzar arrancar vacío reglas sin intervalo configurar "
            "usuarios invitación primer cliente primera moto primer servicio"
        ),
    },
    {
        "slug": "primeros-pasos",
        "titulo": "Inicio: Hoy en el taller",
        "descripcion": "Aprendé a leer el inicio y el medidor de service.",
        "icono": "home",
        "keywords": (
            "inicio dashboard primeros pasos atención alertas últimos servicios "
            "medidor en el taller abiertos"
        ),
    },
    {
        "slug": "clientes",
        "titulo": "Clientes",
        "descripcion": "Registrá, editá y archivá datos de tus clientes.",
        "icono": "users",
        "keywords": (
            "persona nombre teléfono contacto llamada whatsapp alta crear "
            "restaurar eliminar borrar archivar archivados"
        ),
    },
    {
        "slug": "motos",
        "titulo": "Motos",
        "descripcion": "Agregá una moto y consultá su ficha e historial.",
        "icono": "moto-solid",
        "keywords": (
            "patente propietario dueño transferencia kilometraje marca modelo "
            "archivar archivadas restaurar"
        ),
    },
    {
        "slug": "servicios",
        "titulo": "Servicios",
        "descripcion": "Registrá trabajos, kilómetros y mantenimientos realizados.",
        "icono": "service-gear",
        "keywords": (
            "service nuevo abierto finalizado cancelado precio aceite historial "
            "buscar moto patente cliente sugerencias otro trabajo reparación "
            "próximos cambios faltan km vencido aviso hacerlo hoy pendiente "
            "en el taller abiertos sin registro previo sin intervalo "
            "cancelar servicio confirmar"
        ),
    },
    {
        "slug": "mantenimientos",
        "titulo": "Mantenimientos",
        "descripcion": "Entendé cuándo corresponde volver y cómo funcionan las reglas.",
        "icono": "wrench",
        "keywords": (
            "alerta vencido próximo al día sin registro datos insuficientes "
            "meses kilómetros intervalos anticipación reglas sin intervalo "
            "sin alertas configurar"
        ),
    },
    {
        "slug": "seguimiento",
        "titulo": "Seguimiento y WhatsApp",
        "descripcion": "Contactá al cliente, posponé avisos y registrá turnos.",
        "icono": "phone",
        "keywords": (
            "whatsapp pendiente contactado pospuesto turno acordado no interesado "
            "mensaje automático atención"
        ),
    },
    {
        "slug": "buscar-y-apariencia",
        "titulo": "Búsqueda, atajos y apariencia",
        "descripcion": "Encontrá todo más rápido y elegí cómo se ve la pantalla.",
        "icono": "search",
        "keywords": (
            "buscar buscador global atajo ctrl k teclado modo oscuro claro "
            "automático tema apariencia listados paginación página filtros "
            "confirmar confirmación cancelar servicio"
        ),
    },
    {
        "slug": "exportaciones",
        "titulo": "Exportaciones",
        "descripcion": "Descargá tus datos y conocé las copias de seguridad.",
        "icono": "download",
        "keywords": "csv excel backup copia seguridad descargar datos recuperación",
    },
    {
        "slug": "instalar",
        "titulo": "Instalar MotoService",
        "descripcion": "Accedé desde la pantalla de inicio de tu celular.",
        "icono": "plus",
        "keywords": (
            "pwa aplicación app iphone ios safari android chrome internet conexión "
            "pantalla principal sin conexión"
        ),
    },
    {
        "slug": "usuarios-acceso",
        "titulo": "Usuarios y acceso",
        "descripcion": "Creá accesos privados y recuperá una contraseña por email.",
        "icono": "shield",
        "keywords": (
            "usuario propietario cuenta acceso invitación correo email contraseña "
            "recuperar desactivar reactivar reenviar invitación roles"
        ),
    },
    {
        "slug": "preguntas-frecuentes",
        "titulo": "Preguntas frecuentes",
        "descripcion": "Respuestas rápidas a las dudas del día a día.",
        "icono": "help",
        "keywords": (
            "faq ayuda eliminar dueño alerta whatsapp contactado posponer turno "
            "cancelado descargar internet cuenta contraseña email usuario propietario "
            "borrar empezar vacío sin registro previo sin conexión reglas modo oscuro"
        ),
    },
)

# Solo se muestran assets existentes. Los pendientes se documentan en docs/guia.md.
CAPTURAS = {
    "dashboard": (
        "01-dashboard.webp",
        (
            "Inicio «Hoy en el taller» con los indicadores de mantenimientos vencidos, "
            "próximos y en el taller, y la cola Requieren atención con el cartel por "
            "resolver, la línea en espera, patente y medidor de próximo service."
        ),
    ),
    "clientes": (
        "02-clientes-nuevo.webp",
        "Formulario Nuevo cliente con datos ficticios.",
    ),
    "motos": (
        "03-moto-nueva.webp",
        "Formulario Nueva moto con datos ficticios.",
    ),
    "ficha": (
        "04-moto-ficha.webp",
        (
            "Ficha de una moto con la patente, el año y el kilometraje, el propietario, "
            "los botones Registrar servicio, WhatsApp y Editar moto, el texto Archivar, "
            "Información de la moto con Completar datos y Estado de mantenimientos."
        ),
    ),
    "servicios": (
        "05-servicio-nuevo.webp",
        (
            "Formulario Nuevo servicio con el kilometraje escrito y el panel Próximos "
            "cambios mostrando cuánto falta para cada mantenimiento, con alerta en lo "
            "vencido y en lo que está dentro del aviso, y el botón Hacerlo hoy."
        ),
    ),
    "mantenimientos": (
        "06-mantenimientos.webp",
        (
            "Alertas de mantenimiento con las opciones de estado técnico y de seguimiento, "
            "el buscador y el filtro por mantenimiento, y la primera alerta con los "
            "botones WhatsApp y Gestionar."
        ),
    ),
    "configuracion": (
        "07-configuracion.webp",
        "Edición de la regla Cambio de aceite con intervalos y aviso anticipado.",
    ),
    "seguimiento": (
        "08-seguimiento.webp",
        "Panel de seguimiento con contacto, posposición y turno.",
    ),
    "exportaciones": (
        "09-exportaciones.webp",
        "Exportaciones con descargas CSV, Excel completo y bloque de backup.",
    ),
    "tema": (
        "11-selector-tema.webp",
        "Mi cuenta con el selector Tema: Automático, Claro y Oscuro.",
    ),
    "ios": (
        "10-pwa-ios.webp",
        "Menú Compartir de Safari con la opción Agregar a pantalla de inicio.",
    ),
}
