"""Configuración de cada pantalla de sala (TD-31, sección 4 «Pantallas»)."""

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from configuracion.models import Cola
from dispositivos.models import Dispositivo, TipoDispositivo


class VistaSala(models.Model):
    dispositivo = models.OneToOneField(
        Dispositivo,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="vista",
        limit_choices_to={"tipo": TipoDispositivo.PANTALLA},
    )
    colas = models.ManyToManyField(Cola, related_name="pantallas")
    proximos = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
        help_text="Turnos pendientes que se muestran por cola.",
    )
    historial = models.PositiveSmallIntegerField(
        default=6,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
        help_text="Llamados recientes que se muestran.",
    )

    class Meta:
        verbose_name = "vista de sala"
        verbose_name_plural = "vistas de sala"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(proximos__range=(1, 20), historial__range=(1, 20)),
                name="vista_con_limites_razonables",
            )
        ]

    def __str__(self) -> str:
        return str(self.dispositivo)

    def clean(self) -> None:
        if self.dispositivo_id and self.dispositivo.tipo != TipoDispositivo.PANTALLA:
            raise ValidationError(
                {"dispositivo": "Solo una pantalla informativa tiene vista de sala."}
            )
