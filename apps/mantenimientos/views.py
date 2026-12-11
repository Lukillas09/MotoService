from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.usuarios.roles import propietario_required

from .forms import TipoMantenimientoForm
from .models import TipoMantenimiento


@propietario_required
def configuracion_list(request):
    tipos = TipoMantenimiento.objects.order_by("-activo", "nombre", "pk")
    return render(
        request,
        "mantenimientos/configuracion.html",
        {"tipos": tipos},
    )


@propietario_required
def tipo_create(request):
    form = TipoMantenimientoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        tipo = form.save()
        messages.success(request, "Tipo de mantenimiento creado correctamente.")
        return redirect("mantenimientos:tipo_update", pk=tipo.pk)
    return render(
        request,
        "mantenimientos/form.html",
        {
            "form": form,
            "titulo": "Nuevo tipo de mantenimiento",
            "texto_boton": "Crear mantenimiento",
        },
    )


@propietario_required
def tipo_update(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            tipo = get_object_or_404(
                TipoMantenimiento.objects.select_for_update(no_key=True),
                pk=pk,
            )
            form = TipoMantenimientoForm(request.POST or None, instance=tipo)
            if form.is_valid():
                form.save()
                messages.success(
                    request, "Configuración de mantenimiento actualizada."
                )
                return redirect("mantenimientos:configuracion")
    else:
        tipo = get_object_or_404(TipoMantenimiento, pk=pk)
        form = TipoMantenimientoForm(instance=tipo)
    return render(
        request,
        "mantenimientos/form.html",
        {
            "form": form,
            "tipo": tipo,
            "titulo": "Editar mantenimiento",
            "texto_boton": "Guardar configuración",
        },
    )


@propietario_required
@require_POST
@transaction.atomic
def tipo_archive(request, pk):
    tipo = get_object_or_404(
        TipoMantenimiento.objects.select_for_update(no_key=True),
        pk=pk,
        activo=True,
    )
    tipo.activo = False
    tipo.save(update_fields=("activo", "actualizado_en"))
    messages.success(request, "Tipo de mantenimiento desactivado.")
    return redirect("mantenimientos:configuracion")


@propietario_required
@require_POST
@transaction.atomic
def tipo_restore(request, pk):
    tipo = get_object_or_404(
        TipoMantenimiento.objects.select_for_update(no_key=True),
        pk=pk,
        activo=False,
    )
    tipo.activo = True
    tipo.save(update_fields=("activo", "actualizado_en"))
    messages.success(request, "Tipo de mantenimiento restaurado.")
    return redirect("mantenimientos:configuracion")
