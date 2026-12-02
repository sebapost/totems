"""Turnos (sección 7.1). El código público y la cola se fijan al emitir y no cambian."""

from django.db import models

from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.models import Dispositivo
from flujos.models import VersionFlujo
from pacientes.models import FichaPaciente


class EstadoTurno(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    LLAMADO = "llamado", "Llamado"
    EN_ATENCION = "en_atencion", "En atención"
    FINALIZADO = "finalizado", "Finalizado"
    AUSENTE = "ausente", "Ausente"
    CANCELADO = "cancelado", "Cancelado"


class Turno(models.Model):
    codigo = models.CharField(max_length=10)
    servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT, related_name="turnos")
    cola = models.ForeignKey(Cola, on_delete=models.PROTECT, related_name="turnos")
    ventanilla_fija = models.ForeignKey(
        Ventanilla,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="turnos_reservados",
    )
    estado = models.CharField(
        max_length=12, choices=EstadoTurno.choices, default=EstadoTurno.PENDIENTE
    )
    emitido_en = models.DateTimeField()
    dia = models.DateField(help_text="Día local de emisión; la numeración se reinicia cada día.")
    numero = models.PositiveIntegerField()
    ficha = models.ForeignKey(
        FichaPaciente, null=True, blank=True, on_delete=models.PROTECT, related_name="turnos"
    )
    dispositivo = models.ForeignKey(Dispositivo, on_delete=models.PROTECT, related_name="turnos")
    clave_emision = models.UUIDField()
    version_flujo = models.ForeignKey(VersionFlujo, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["emitido_en", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["dispositivo", "clave_emision"], name="emision_idempotente"
            ),
            models.UniqueConstraint(
                fields=["servicio", "dia", "numero"], name="numero_unico_por_servicio_y_dia"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} ({self.dia:%d-%m-%Y})"
