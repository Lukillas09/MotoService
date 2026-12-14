from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path

from apps.core import views as core_views
from apps.usuarios import views as usuarios_views


urlpatterns = [
    path(
        "admin/login/",
        usuarios_views.login_admin_protegido,
        name="admin_login_protegido",
    ),
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        usuarios_views.IniciarSesionView.as_view(),
        name="login",
    ),
    # Pública a propósito: con la sesión vencida, "Salir" no debe mandar al login
    # con ?next=/accounts/logout/ (el logout es POST y al volver daría 405).
    path(
        "accounts/logout/",
        login_not_required(auth_views.LogoutView.as_view()),
        name="logout",
    ),
    path(
        "accounts/password-reset/",
        usuarios_views.RecuperarContrasenaView.as_view(),
        name="password_reset",
    ),
    path(
        "accounts/password-reset/done/",
        usuarios_views.RecuperarContrasenaEnviadaView.as_view(),
        name="password_reset_done",
    ),
    path(
        "accounts/reset/<uidb64>/<token>/",
        usuarios_views.ConfirmarNuevaContrasenaView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "accounts/reset/done/",
        usuarios_views.ContrasenaActualizadaView.as_view(),
        name="password_reset_complete",
    ),
    path("service-worker.js", core_views.service_worker, name="service-worker"),
    path("robots.txt", core_views.robots_txt, name="robots"),
    path("clientes/", include("apps.clientes.urls")),
    path("motos/", include("apps.motos.urls")),
    path("servicios/", include("apps.servicios.urls")),
    path("mantenimientos/", include("apps.notificaciones.urls")),
    path("mantenimientos/", include("apps.mantenimientos.urls")),
    path("exportaciones/", include("apps.exportaciones.urls")),
    path("", include("apps.usuarios.urls")),
    path("", include("apps.core.urls")),
]
