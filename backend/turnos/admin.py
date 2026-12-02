from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from turnos.models import Turno


@admin.register(Turno)
class TurnoAdmin(admin.ModelAdmin[Turno]):
    """Consulta de turnos. Se gestionan desde la ventanilla, no desde aquí."""

    list_display = ["codigo", "servicio", "estado", "emitido_en", "ventanilla_fija", "dispositivo"]
    list_filter = ["estado", "servicio", "dia"]
    search_fields = ["codigo"]
    exclude = ["ficha", "clave_emision"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
