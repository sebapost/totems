from typing import Any

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.http import HttpRequest

from accesos.models import AutorizacionPuesto


@admin.register(AutorizacionPuesto)
class AutorizacionPuestoAdmin(admin.ModelAdmin[AutorizacionPuesto]):
    list_display = ["usuario", "ventanilla", "en_uso"]
    list_filter = ["ventanilla", "en_uso"]
    search_fields = ["usuario__username", "ventanilla__nombre"]
    readonly_fields = ["en_uso"]


admin.site.unregister(User)


@admin.register(User)
class UsuarioAdmin(UserAdmin[User]):
    """Un administrador que no es superusuario gestiona cuentas y roles, sin escalar."""

    def get_readonly_fields(
        self, request: HttpRequest, obj: Any = None
    ) -> list[str] | tuple[str, ...]:
        propios = super().get_readonly_fields(request, obj)
        if _es_superusuario(request):
            return propios
        return [*propios, "is_superuser", "is_staff", "user_permissions"]

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        if obj is not None and obj.is_superuser and not _es_superusuario(request):
            return False
        return super().has_change_permission(request, obj)


def _es_superusuario(request: HttpRequest) -> bool:
    return bool(getattr(request.user, "is_superuser", False))
