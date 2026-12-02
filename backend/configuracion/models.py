"""Catálogo central: colas, servicios y ventanillas (TD-07). Ver docs/glosario.md."""

from datetime import time

from django.core.validators import RegexValidator
from django.db import models

PATRON_PREFIJO = r"^[A-Z]{1,3}$"


class Cola(models.Model):
    nombre = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Servicio(models.Model):
    nombre_publico = models.CharField(max_length=80)
    prefijo = models.CharField(
        max_length=3,
        unique=True,
        validators=[RegexValidator(PATRON_PREFIJO, "Use de una a tres letras mayúsculas (A-Z).")],
        help_text="Inicio del código público del turno, por ejemplo A en A012.",
    )
    cola = models.ForeignKey(Cola, on_delete=models.PROTECT, related_name="servicios")
    habilitado = models.BooleanField(
        default=True,
        help_text="Deshabilitado impide nuevas emisiones y conserva los turnos existentes.",
    )
    hora_apertura = models.TimeField()
    hora_cierre = models.TimeField()

    class Meta:
        ordering = ["prefijo"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(prefijo__regex=PATRON_PREFIJO),
                name="servicio_prefijo_mayusculas",
            ),
            models.CheckConstraint(
                condition=models.Q(hora_apertura__lt=models.F("hora_cierre")),
                name="servicio_abre_antes_de_cerrar",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.prefijo} · {self.nombre_publico}"

    def admite_emision(self, hora: time) -> bool:
        return self.habilitado and self.hora_apertura <= hora < self.hora_cierre


class Ventanilla(models.Model):
    nombre = models.CharField(max_length=40, unique=True)
    rotulo_publico = models.CharField(max_length=40)
    servicios = models.ManyToManyField(Servicio, related_name="ventanillas", blank=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre

    def atiende(self, servicio: Servicio) -> bool:
        return self.servicios.filter(pk=servicio.pk).exists()
