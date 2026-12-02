"""Recorridos del tótem: borrador editable y versiones publicadas inmutables (TD-05/TD-06)."""

from typing import Any

from django.conf import settings
from django.db import models


def borrador_inicial() -> dict[str, Any]:
    return {
        "inicio": "inicio",
        "inactividad_segundos": 60,
        "pantallas": [{"id": "inicio", "titulo": "¿Qué necesita?", "botones": []}],
    }


class Flujo(models.Model):
    """Perfil de recorrido. Lo comparten los tótems que lo tienen asignado."""

    nombre = models.CharField(max_length=80, unique=True)
    borrador = models.JSONField(
        default=borrador_inicial,
        help_text="Definición en edición. Los tótems ven solo la última versión publicada.",
    )

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre

    def version_vigente(self) -> "VersionFlujo | None":
        return self.versiones.order_by("-numero").first()


class VersionFlujo(models.Model):
    flujo = models.ForeignKey(Flujo, on_delete=models.PROTECT, related_name="versiones")
    numero = models.PositiveIntegerField()
    definicion = models.JSONField()
    publicada_en = models.DateTimeField(auto_now_add=True)
    publicada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        verbose_name = "versión publicada"
        verbose_name_plural = "versiones publicadas"
        ordering = ["flujo", "-numero"]
        constraints = [
            models.UniqueConstraint(fields=["flujo", "numero"], name="version_unica_por_flujo")
        ]

    def __str__(self) -> str:
        return f"{self.flujo} v{self.numero}"
