"""Admin de consulta para registros que solo cambian por sus operaciones (turnos, bitácora…)."""

from typing import Any

from django.contrib import admin
from django.db import models
from django.http import HttpRequest


class SoloLecturaAdmin[M: models.Model](admin.ModelAdmin[M]):
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
