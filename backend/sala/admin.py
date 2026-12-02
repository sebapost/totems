from django.contrib import admin
from django.forms import ModelForm
from django.http import HttpRequest

from sala.avisos import avisar_reconfiguracion
from sala.models import VistaSala


@admin.register(VistaSala)
class VistaSalaAdmin(admin.ModelAdmin[VistaSala]):
    list_display = ["dispositivo", "proximos", "historial"]
    filter_horizontal = ["colas"]

    def save_related(
        self, request: HttpRequest, form: ModelForm[VistaSala], formsets: list[object], change: bool
    ) -> None:
        super().save_related(request, form, formsets, change)
        # La pantalla conectada se reconecta y se suscribe a sus nuevas colas.
        avisar_reconfiguracion(form.instance.pk)
