from django.contrib import admin, messages
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.utils.cache import add_never_cache_headers

from dispositivos.conexion import conexion
from dispositivos.models import Dispositivo, nuevo_token
from turnos import reloj


@admin.register(Dispositivo)
class DispositivoAdmin(admin.ModelAdmin[Dispositivo]):
    list_display = ["nombre", "tipo", "flujo", "activo", "ultima_comunicacion", "estado_conexion"]
    list_editable = ["flujo"]
    list_filter = ["tipo", "activo"]
    search_fields = ["nombre"]
    actions = ["revocar"]

    def save_model(
        self, request: HttpRequest, obj: Dispositivo, form: ModelForm[Dispositivo], change: bool
    ) -> None:
        if not change:
            # El token vive solo en esta solicitud: no pasa por la sesión ni por la base.
            token, obj.huella_token = nuevo_token()
            request.token_dispositivo = token  # type: ignore[attr-defined]
        super().save_model(request, obj, form, change)

    def response_add(
        self, request: HttpRequest, obj: Dispositivo, post_url_continue: str | None = None
    ) -> HttpResponse:
        """Muestra el token una sola vez, sin redirigir, y prohíbe guardar la página en caché."""
        token: str = request.token_dispositivo  # type: ignore[attr-defined]
        respuesta = TemplateResponse(
            request,
            "admin/dispositivos/token_unico.html",
            {**self.admin_site.each_context(request), "dispositivo": obj, "token": token},
        )
        add_never_cache_headers(respuesta)
        return respuesta

    @admin.display(description="Conexión")
    def estado_conexion(self, dispositivo: Dispositivo) -> str:
        return conexion(dispositivo.ultima_comunicacion, reloj.ahora()).label

    @admin.action(description="Revocar los equipos seleccionados", permissions=["change"])
    def revocar(self, request: HttpRequest, equipos: QuerySet[Dispositivo]) -> None:
        cantidad = equipos.update(activo=False)
        self.message_user(request, f"{cantidad} equipo(s) revocado(s).", messages.SUCCESS)
