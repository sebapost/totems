from django.contrib import admin

from config.solo_lectura import SoloLecturaAdmin
from turnos.models import Turno


@admin.register(Turno)
class TurnoAdmin(SoloLecturaAdmin[Turno]):
    """Consulta de turnos. Se gestionan desde la ventanilla, no desde aquí."""

    list_display = [
        "codigo",
        "servicio",
        "estado",
        "preferencial",
        "emitido_en",
        "ventanilla_fija",
        "ventanilla",
    ]
    list_filter = ["estado", "preferencial", "servicio", "dia"]
    search_fields = ["codigo"]
    exclude = ["ficha", "clave_emision"]
