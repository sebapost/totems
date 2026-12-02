from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from atencion.models import Jornada


@admin.register(Jornada)
class JornadaAdmin(admin.ModelAdmin[Jornada]):
    """Solo consulta: la jornada se abre desde la ventanilla y queda en la bitácora."""

    list_display = ["dia", "abierta_en", "abierta_por", "cerrada_en"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
