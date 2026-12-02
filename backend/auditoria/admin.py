from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from auditoria.models import Evento


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin[Evento]):
    """Solo lectura: la bitácora no se edita."""

    list_display = ["momento", "tipo", "usuario", "dispositivo", "turno"]
    list_filter = ["tipo"]
    date_hierarchy = "momento"

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
