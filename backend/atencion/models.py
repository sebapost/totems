"""Jornada de atención (TD-21). Ver docs/glosario.md.

El ámbito inicial es todo el hospital: existe a lo más una jornada activa, y la
base lo garantiza aunque lleguen aperturas simultáneas.
"""

from django.conf import settings
from django.db import models


class Jornada(models.Model):
    dia = models.DateField(help_text="Día local en que se abrió.")
    abierta_en = models.DateTimeField()
    abierta_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    cerrada_en = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-abierta_en"]
        permissions = [
            ("abrir_jornada", "Puede abrir la jornada"),
            ("cerrar_jornada", "Puede cerrar la jornada"),
        ]
        constraints = [
            models.UniqueConstraint(
                models.Value(True),
                condition=models.Q(cerrada_en__isnull=True),
                name="una_jornada_activa",
            )
        ]

    def __str__(self) -> str:
        return f"Jornada del {self.dia:%d-%m-%Y}"
