"""URLconf de prueba: una vista pública marcada y una vista "olvidada" sin protección."""

from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.urls import include, path


@login_not_required
def publica(request):
    # No HTML, como /healthz/: PrivateHtmlNoStoreMiddleware sólo consulta al
    # usuario cuando la respuesta es HTML.
    return HttpResponse("publica", content_type="text/plain")


def olvidada(request):
    # Sin @login_required a propósito: simula una vista nueva a la que nadie le
    # puso protección. Debe quedar privada igual.
    return HttpResponse("dato privado")


urlpatterns = [
    path("publica/", publica),
    path("olvidada/", olvidada),
    path("", include("config.urls")),
]
