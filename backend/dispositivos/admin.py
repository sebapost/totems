from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from dispositivos.models import Dispositivo


@admin.register(Dispositivo)
class DispositivoAdmin(admin.ModelAdmin[Dispositivo]):
    list_display = ["nombre", "tipo", "flujo", "activo", "registrado_en"]
    list_editable = ["flujo"]
    list_filter = ["tipo", "activo"]
    search_fields = ["nombre"]
    actions = ["revocar"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        # El alta entrega un token que se muestra una sola vez: se hace con
        # `manage.py registrar_dispositivo`.
        return False

    @admin.action(description="Revocar los equipos seleccionados")
    def revocar(self, request: HttpRequest, equipos: QuerySet[Dispositivo]) -> None:
        cantidad = equipos.update(activo=False)
        self.message_user(request, f"{cantidad} equipo(s) revocado(s).", messages.SUCCESS)
