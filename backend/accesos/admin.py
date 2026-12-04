from typing import Any

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Permission, User
from django.db.models import QuerySet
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
        return [*propios, "is_superuser", "is_staff"]

    def formfield_for_manytomany(self, db_field: Any, request: HttpRequest, **kwargs: Any) -> Any:
        if db_field.name == "user_permissions" and not _es_superusuario(request):
            kwargs["queryset"] = otorgables()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        """El formulario solo muestra los otorgables: el resto de los permisos se conserva."""
        if _es_superusuario(request) or not change:
            super().save_related(request, form, formsets, change)
            return
        otros = list(form.instance.user_permissions.exclude(pk__in=otorgables()))
        super().save_related(request, form, formsets, change)
        form.instance.user_permissions.add(*otros)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        if obj is not None and obj.is_superuser and not _es_superusuario(request):
            return False
        return super().has_change_permission(request, obj)


# Permisos sueltos que un administrador puede dar: habilitar a un operador para la jornada.
OTORGABLES = ("abrir_jornada", "cerrar_jornada")


def otorgables() -> QuerySet[Permission]:
    return Permission.objects.filter(content_type__app_label="atencion", codename__in=OTORGABLES)


def _es_superusuario(request: HttpRequest) -> bool:
    # User y AnonymousUser tienen is_superuser.
    return request.user.is_superuser
