from django.contrib import admin

from atencion.models import Jornada
from config.solo_lectura import SoloLecturaAdmin


@admin.register(Jornada)
class JornadaAdmin(SoloLecturaAdmin[Jornada]):
    """Solo consulta: la jornada se abre desde la ventanilla y queda en la bitácora."""

    list_display = ["dia", "abierta_en", "abierta_por", "cerrada_en"]
