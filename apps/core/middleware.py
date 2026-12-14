from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.urls import reverse
from django.utils.cache import patch_cache_control


class LoginRequeridoPorDefecto(LoginRequiredMiddleware):
    """Toda vista exige sesión salvo que se la marque con ``@login_not_required``.

    Cambia dos cosas respecto del middleware de Django:

    - Consulta la marca *antes* de ``request.user``. Django evalúa primero el
      usuario, lo que carga la sesión en cada request: ``/healthz/`` dejaría de
      responder 503 con la base caída y el login ya no podría convertir ese error
      en su propia respuesta 503.
    - Exceptúa el admin, que autentica con su propio login (con límite de
      intentos) y cuyas redirecciones, como la de ``/admin/logout/``, no deben
      cambiar.
    """

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not getattr(view_func, "login_required", True):
            return None
        if request.path_info.startswith(reverse("admin:index")):
            return None
        return super().process_view(request, view_func, view_args, view_kwargs)


class CabecerasSeguridadMiddleware:
    """CSP, Permissions-Policy y X-Robots-Tag en todas las respuestas."""

    CABECERAS_CSP = {
        "enforce": "Content-Security-Policy",
        "report-only": "Content-Security-Policy-Report-Only",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # CSP_MODO="off" quita sólo la CSP; las otras dos se mandan siempre.
        cabecera_csp = self.CABECERAS_CSP.get(settings.CSP_MODO)
        if cabecera_csp:
            response[cabecera_csp] = settings.CSP_POLITICA
        # Si algún día se usa la cámara (p. ej. para leer patentes) hay que
        # habilitar camera=(self) en settings.PERMISSIONS_POLICY.
        response["Permissions-Policy"] = settings.PERMISSIONS_POLICY
        # Si algún día se agrega una página pública de venta en este mismo Django,
        # hay que excluirla de X-Robots-Tag, robots.txt y el meta robots.
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response


class PrivateHtmlNoStoreMiddleware:
    """Evita que el navegador conserve páginas privadas autenticadas."""

    def __init__(self, get_response):
        self.get_response = get_response
        static_path = urlsplit(settings.STATIC_URL).path
        self.static_prefix = f"/{static_path.lstrip('/')}"
        if not self.static_prefix.endswith("/"):
            self.static_prefix = f"{self.static_prefix}/"

    def __call__(self, request):
        response = self.get_response(request)
        if self._debe_evitar_cache(request, response):
            patch_cache_control(response, private=True, no_store=True)
            if "Pragma" not in response:
                response["Pragma"] = "no-cache"
            if "Expires" not in response:
                response["Expires"] = "0"
        return response

    def _debe_evitar_cache(self, request, response):
        # El tipo se revisa antes que el usuario: así las respuestas que no son
        # HTML (como /healthz/) no cargan la sesión ni consultan la base.
        content_type = response.headers.get("Content-Type", "")
        media_type = content_type.partition(";")[0].strip().lower()
        if media_type != "text/html":
            return False

        usuario = getattr(request, "user", None)
        if not usuario or not usuario.is_authenticated:
            return False

        ruta = request.path_info
        if ruta == self.static_prefix.removesuffix("/") or ruta.startswith(
            self.static_prefix
        ):
            return False

        resolver_match = getattr(request, "resolver_match", None)
        if resolver_match and resolver_match.url_name in {"login", "service-worker", "offline"}:
            return False

        content_disposition = response.headers.get("Content-Disposition", "")
        cache_control = response.headers.get("Cache-Control", "")
        if (
            "attachment" in content_disposition.lower()
            and "no-store" in cache_control.lower()
        ):
            return False

        return True
