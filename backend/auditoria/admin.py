from django.contrib import admin

from auditoria.models import Evento
from config.solo_lectura import SoloLecturaAdmin


@admin.register(Evento)
class EventoAdmin(SoloLecturaAdmin[Evento]):
    """Solo lectura: la bitácora no se edita."""

    list_display = ["momento", "tipo", "usuario", "dispositivo", "turno"]
    list_filter = ["tipo"]
    date_hierarchy = "momento"
