"""Django Admin: entra quien `puede_administrar`, sin depender de marcar is_staff."""

from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.models import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.http import HttpRequest

from accesos.permisos import puede_administrar


class FormularioDeAcceso(AdminAuthenticationForm):
    def confirm_login_allowed(self, user: AbstractBaseUser) -> None:
        if not puede_administrar(user):
            raise ValidationError(
                self.error_messages["invalid_login"],
                code="invalid_login",
                params={"username": self.username_field.verbose_name},
            )


class SitioAdmin(AdminSite):
    login_form = FormularioDeAcceso

    def has_permission(self, request: HttpRequest) -> bool:
        return puede_administrar(request.user)
