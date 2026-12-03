"""Turnos (sección 7.1). El código público y la cola se fijan al emitir y no cambian."""

from django.db import models

from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.models import Dispositivo
from flujos.models import VersionFlujo
from pacientes.models import FichaPaciente


class EstadoTurno(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    ASIGNADO = "asignado", "Asignado"
    LLAMADO = "llamado", "Llamado"
    EN_ATENCION = "en_atencion", "En atención"
    FINALIZADO = "finalizado", "Finalizado"
    AUSENTE = "ausente", "Ausente"
    CANCELADO = "cancelado", "Cancelado"


# Un puesto atiende de a un turno: el que tiene asignado, llamado o en atención.
EN_CURSO = [EstadoTurno.ASIGNADO, EstadoTurno.LLAMADO, EstadoTurno.EN_ATENCION]
# Estados a los que solo se llega después de llamar al turno.
LLAMADOS = [
    EstadoTurno.LLAMADO,
    EstadoTurno.EN_ATENCION,
    EstadoTurno.FINALIZADO,
    EstadoTurno.AUSENTE,
]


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
    ventanilla = models.ForeignKey(
        Ventanilla,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="turnos_asignados",
        help_text="Puesto que recibió el turno. Vacío mientras espera en la cola.",
    )
    llamado_en = models.DateTimeField(
        null=True, blank=True, help_text="Último llamado, incluidas las repeticiones."
    )
    preferencial = models.BooleanField(
        default=False, help_text="Se atiende antes en las colas con regla preferencial."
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
            models.CheckConstraint(
                condition=models.Q(estado=EstadoTurno.PENDIENTE, ventanilla__isnull=True)
                | models.Q(estado=EstadoTurno.CANCELADO)
                | (
                    ~models.Q(estado__in=[EstadoTurno.PENDIENTE, EstadoTurno.CANCELADO])
                    & models.Q(ventanilla__isnull=False)
                ),
                name="turno_con_ventanilla_segun_estado",
            ),
            models.CheckConstraint(
                condition=~models.Q(estado__in=LLAMADOS) | models.Q(llamado_en__isnull=False),
                name="turno_llamado_con_hora",
            ),
            models.UniqueConstraint(
                fields=["ventanilla"],
                condition=models.Q(estado__in=EN_CURSO),
                name="un_turno_en_curso_por_ventanilla",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} ({self.dia:%d-%m-%Y})"
