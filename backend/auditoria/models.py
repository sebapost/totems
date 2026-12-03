"""Bitácora (sección 9 de la EETT).

Cada evento lleva hora del servidor, su responsable (usuario o equipo) y, si
corresponde, el turno por su identificador interno. Nunca guarda el RUT.
"""

from typing import Any

from django.conf import settings
from django.db import models
from django.utils import timezone


class TipoEvento(models.TextChoices):
    EMISION = "emision", "Emisión de turno"
    PUBLICACION_FLUJO = "publicacion_flujo", "Publicación de flujo"
    APERTURA_JORNADA = "apertura_jornada", "Apertura de jornada"
    ASIGNACION = "asignacion", "Asignación a ventanilla"
    LLAMADO = "llamado", "Llamado"
    REPETICION_LLAMADO = "repeticion_llamado", "Repetición del llamado"
    INICIO_ATENCION = "inicio_atencion", "Inicio de atención"
    FIN_ATENCION = "fin_atencion", "Fin de atención"
    INASISTENCIA = "inasistencia", "Inasistencia"
    DEVOLUCION = "devolucion", "Devolución a la cola"
    APERTURA_PUESTO = "apertura_puesto", "Apertura de puesto"
    PAUSA_PUESTO = "pausa_puesto", "Pausa de puesto"
    REANUDACION_PUESTO = "reanudacion_puesto", "Reanudación de puesto"
    CIERRE_PUESTO = "cierre_puesto", "Cierre de puesto"
    CAMBIO_CONFIGURACION = "cambio_configuracion", "Cambio de configuración"
    REASIGNACION = "reasignacion", "Reasignación por supervisión"
    CANCELACION = "cancelacion", "Cancelación por supervisión"
    CIERRE_JORNADA = "cierre_jornada", "Cierre de jornada"


class Evento(models.Model):
    tipo = models.CharField(max_length=30, choices=TipoEvento.choices)
    momento = models.DateTimeField(default=timezone.now)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    dispositivo = models.ForeignKey(
        "dispositivos.Dispositivo",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    turno = models.ForeignKey(
        "turnos.Turno", null=True, blank=True, on_delete=models.PROTECT, related_name="eventos"
    )
    detalle = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-momento", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(usuario__isnull=False) | models.Q(dispositivo__isnull=False),
                name="evento_con_responsable",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} · {self.momento:%Y-%m-%d %H:%M:%S}"

    @classmethod
    def registrar(cls, tipo: TipoEvento, **campos: Any) -> "Evento":
        return cls.objects.create(tipo=tipo, **campos)
