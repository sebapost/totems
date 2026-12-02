"""Roles y autorización de puestos (TD-01). Ver docs/glosario.md."""

from django.conf import settings
from django.db import models

from configuracion.models import Ventanilla


class Rol(models.TextChoices):
    """Cada rol es un grupo de Django con este mismo nombre."""

    OPERADOR = "operador", "Operador de ventanilla"
    SUPERVISOR = "supervisor", "Supervisor de atención"
    ADMINISTRADOR = "administrador", "Administrador del sistema"


class AutorizacionPuesto(models.Model):
    """Permiso de un usuario para operar una ventanilla.

    `en_uso` marca el puesto que el operador eligió. Las restricciones parciales
    impiden que un operador use dos puestos o que dos operadores usen el mismo.
    Como el uso vive en la autorización, retirarla libera el puesto.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="autorizaciones"
    )
    ventanilla = models.ForeignKey(
        Ventanilla, on_delete=models.CASCADE, related_name="autorizaciones"
    )
    en_uso = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = "autorización de puesto"
        verbose_name_plural = "autorizaciones de puesto"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "ventanilla"], name="autorizacion_unica"),
            models.UniqueConstraint(
                fields=["usuario"],
                condition=models.Q(en_uso=True),
                name="operador_usa_un_puesto",
            ),
            models.UniqueConstraint(
                fields=["ventanilla"],
                condition=models.Q(en_uso=True),
                name="puesto_con_un_operador",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.usuario} → {self.ventanilla}"
