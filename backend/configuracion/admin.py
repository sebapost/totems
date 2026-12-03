from datetime import time
from typing import Any

from django.contrib import admin
from django.db import models
from django.forms import ModelForm
from django.http import HttpRequest

from auditoria.models import Evento, TipoEvento
from configuracion.models import Cola, Servicio, Ventanilla
from turnos import reloj


def _valor(valor: Any) -> Any:
    """Valor del formulario en un formato que la bitácora (JSON) puede guardar."""
    if isinstance(valor, models.Model):
        return valor.pk
    if isinstance(valor, time):
        return valor.isoformat()
    if isinstance(valor, models.QuerySet):
        return sorted(valor.values_list("pk", flat=True))
    return valor


class RegistraCambiosAdmin[M: models.Model](admin.ModelAdmin[M]):
    """TD-17: cada alta o cambio de configuración queda en la bitácora con sus campos.

    Las asignaciones vigentes no se tocan: las reglas nuevas rigen para las
    próximas selecciones.
    """

    def save_related(
        self, request: HttpRequest, form: ModelForm[M], formsets: Any, change: bool
    ) -> None:
        super().save_related(request, form, formsets, change)
        if form.changed_data:
            Evento.registrar(
                TipoEvento.CAMBIO_CONFIGURACION,
                momento=reloj.ahora(),
                usuario=request.user,
                detalle={
                    "modelo": form.instance._meta.model_name,
                    "id": form.instance.pk,
                    "cambios": {c: _valor(form.cleaned_data[c]) for c in form.changed_data},
                },
            )


class ServicioEnCola(admin.TabularInline[Servicio, Cola]):
    model = Servicio
    extra = 0
    fields = ["prefijo", "nombre_publico", "habilitado", "peso"]
    show_change_link = True


@admin.register(Cola)
class ColaAdmin(RegistraCambiosAdmin[Cola]):
    list_display = ["nombre", "orden", "regla_preferencial", "asignacion", "seleccion_puesto"]
    search_fields = ["nombre"]
    inlines = [ServicioEnCola]


@admin.register(Servicio)
class ServicioAdmin(RegistraCambiosAdmin[Servicio]):
    list_display = [
        "prefijo",
        "nombre_publico",
        "cola",
        "hora_apertura",
        "hora_cierre",
        "peso",
        "politica_destino",
        "habilitado",
    ]
    list_filter = ["habilitado", "cola"]
    list_editable = ["habilitado"]
    search_fields = ["prefijo", "nombre_publico"]


@admin.register(Ventanilla)
class VentanillaAdmin(RegistraCambiosAdmin[Ventanilla]):
    list_display = ["nombre", "rotulo_publico", "pausada"]
    search_fields = ["nombre", "rotulo_publico"]
    filter_horizontal = ["servicios"]
