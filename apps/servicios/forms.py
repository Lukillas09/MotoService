from django import forms
from django.db.models import Q
from django.urls import reverse

from apps.core.forms import BootstrapFormMixin
from apps.core.numeros import formatear_miles
from apps.mantenimientos.models import TipoMantenimiento
from apps.motos.models import Moto

from .models import Servicio
from .services import kilometraje_menor_sin_confirmar


class MotoServicioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, moto):
        patente = moto.patente or "Sin patente"
        return (
            f"{patente} — {moto.marca} {moto.modelo} — "
            f"{moto.cliente.nombre_completo}"
        )


class ServicioForm(BootstrapFormMixin, forms.ModelForm):
    # El buscador (templates/servicios/partials/buscador_moto.html) completa este campo oculto.
    moto = MotoServicioChoiceField(
        label="Moto",
        queryset=Moto.objects.none(),
        empty_label="Seleccioná una moto",
        # autocomplete="off": Firefox restaura los hidden al recargar y guardaría una moto que el usuario no ve.
        widget=forms.HiddenInput(attrs={"autocomplete": "off"}),
        error_messages={
            "required": "Elegí la moto del servicio.",
            "invalid_choice": "Esa moto no está disponible. Buscala de nuevo.",
        },
    )
    mantenimientos = forms.ModelMultipleChoiceField(
        label="Trabajos de mantenimiento",
        queryset=TipoMantenimiento.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Marcá todos los trabajos realizados en esta visita.",
    )
    # Casilla sólo de formulario: no es un TipoMantenimiento ni se guarda; el detalle va en trabajos_adicionales.
    otro_trabajo = forms.BooleanField(label="Otro", required=False)
    confirmar_kilometraje_menor = forms.BooleanField(
        label="Confirmo que el kilometraje ingresado es menor al último registrado",
        required=False,
        help_text=(
            "Usá esta confirmación sólo si verificaste que el valor histórico es correcto. "
            "La ficha de la moto no reducirá su último kilometraje conocido."
        ),
    )

    class Meta:
        model = Servicio
        fields = (
            "moto",
            "fecha",
            "kilometraje",
            "estado",
            "trabajos_adicionales",
            "observaciones",
            "precio_total",
        )
        labels = {
            "moto": "Moto",
            "trabajos_adicionales": "Otros trabajos realizados",
            "precio_total": "Precio total",
        }
        help_texts = {
            "kilometraje": "Kilometraje registrado al recibir o entregar la moto.",
            "trabajos_adicionales": (
                "Detallá reparaciones o tareas que no aparecen en la lista."
            ),
        }
        widgets = {
            "fecha": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "kilometraje": forms.NumberInput(
                attrs={"inputmode": "numeric", "min": 0}
            ),
            "trabajos_adicionales": forms.Textarea(attrs={"rows": 4}),
            "observaciones": forms.Textarea(attrs={"rows": 4}),
            "precio_total": forms.NumberInput(
                attrs={"inputmode": "decimal", "min": 0, "step": "0.01"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk:
            self.fields.pop("moto")
            tipos_actuales = self.instance.mantenimientos_realizados.values_list(
                "tipo_mantenimiento_id", flat=True
            )
            self.fields["mantenimientos"].queryset = TipoMantenimiento.objects.filter(
                Q(activo=True) | Q(pk__in=tipos_actuales)
            ).order_by("nombre", "pk")
            self.initial.setdefault("mantenimientos", list(tipos_actuales))
            self.initial.setdefault(
                "otro_trabajo", bool((self.instance.trabajos_adicionales or "").strip())
            )
        else:
            motos = Moto.objects.filter(
                activo=True,
                cliente__activo=True,
            ).select_related("cliente")
            self.fields["moto"].queryset = motos.order_by(
                "patente", "marca", "modelo", "pk"
            )
            self.fields["moto"].widget.attrs.update(
                {
                    "hx-get": reverse("servicios:moto_context"),
                    "hx-trigger": "change",
                    "hx-target": "#moto-contexto",
                    "hx-swap": "innerHTML",
                    # Si se elige otra moto antes de que llegue la respuesta, vale la última.
                    "hx-sync": "this:replace",
                }
            )
            self.fields["mantenimientos"].queryset = (
                TipoMantenimiento.objects.filter(activo=True).order_by("nombre", "pk")
            )

        # Sin clases de Bootstrap: "Otro" debe verse igual que las casillas de mantenimientos (grilla de pages.css).
        for nombre in ("mantenimientos", "otro_trabajo"):
            self.fields[nombre].widget.attrs.pop("class", None)
        if "moto" in self.fields:
            self.fields["moto"].widget.attrs.pop("class", None)

        # Contrato con app.js: la casilla "Otro" apunta al textarea donde se cuenta el trabajo.
        textarea = self["trabajos_adicionales"]
        self.fields["otro_trabajo"].widget.attrs["data-otro-trabajo"] = textarea.id_for_label
        if self["otro_trabajo"].value():
            self.fields["trabajos_adicionales"].widget.attrs["aria-required"] = "true"

    def clean(self):
        datos = super().clean()
        if (
            datos.get("otro_trabajo")
            and "trabajos_adicionales" not in self.errors
            and not (datos.get("trabajos_adicionales") or "").strip()
        ):
            self.add_error(
                "trabajos_adicionales",
                "Contá qué trabajo hiciste en «Otros trabajos realizados» o desmarcá «Otro».",
            )
        moto = self.instance.moto if self.instance.pk else datos.get("moto")
        if kilometraje_menor_sin_confirmar(
            self.instance,
            moto,
            datos.get("kilometraje"),
            datos.get("confirmar_kilometraje_menor"),
        ):
            self.add_error(
                "confirmar_kilometraje_menor",
                (
                    "Confirmá el kilometraje menor para guardar este servicio. "
                    f"El último registrado es {formatear_miles(moto.kilometraje_actual)} km."
                ),
            )
        return datos


class ServicioFiltroForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(
        label="Buscar",
        required=False,
        widget=forms.SearchInput(
            attrs={
                "placeholder": "Patente, moto, cliente, teléfono o trabajo",
                "autocomplete": "off",
            }
        ),
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=(("", "Todos"), *Servicio.Estado.choices),
    )
    desde = forms.DateField(
        label="Desde",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    hasta = forms.DateField(
        label="Hasta",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def clean(self):
        datos = super().clean()
        desde = datos.get("desde")
        hasta = datos.get("hasta")
        if desde and hasta and desde > hasta:
            raise forms.ValidationError(
                "La fecha desde no puede ser posterior a la fecha hasta."
            )
        return datos
