"""Tótems y pantallas registrados en el servidor (TD-02). Ver docs/glosario.md."""

import hashlib
import secrets

from django.db import models
from django.db.models import Q

from dispositivos.conexion import RESOLUCION
from turnos import reloj


class TipoDispositivo(models.TextChoices):
    TOTEM = "totem", "Tótem"
    PANTALLA = "pantalla", "Pantalla informativa"


def _huella(token: str) -> str:
    # El token es aleatorio de 256 bits: SHA-256 basta, no hace falta un hash lento.
    return hashlib.sha256(token.encode()).hexdigest()


def nuevo_token() -> tuple[str, str]:
    """Devuelve (token, huella). El token se entrega una vez; solo la huella se guarda."""
    token = secrets.token_urlsafe(32)
    return token, _huella(token)


class Dispositivo(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    tipo = models.CharField(max_length=10, choices=TipoDispositivo.choices)
    huella_token = models.CharField(max_length=64, unique=True, editable=False)
    activo = models.BooleanField(default=True, editable=False)
    flujo = models.ForeignKey(
        "flujos.Flujo",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="totems",
        help_text="Solo tótems. Varios tótems pueden compartir un flujo.",
    )
    registrado_en = models.DateTimeField(auto_now_add=True)
    ultima_comunicacion = models.DateTimeField(
        "última comunicación",
        null=True,
        blank=True,
        editable=False,
        help_text="Última solicitud o conexión del equipo.",
    )

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoDispositivo.values), name="dispositivo_tipo_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(flujo__isnull=True) | models.Q(tipo=TipoDispositivo.TOTEM),
                name="solo_totems_con_flujo",
                violation_error_message="Solo un tótem puede tener flujo.",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.get_tipo_display()})"

    @classmethod
    def registrar(cls, nombre: str, tipo: TipoDispositivo) -> tuple["Dispositivo", str]:
        """Crea el equipo y devuelve su token. El token no se puede recuperar después."""
        token, huella = nuevo_token()
        return cls.objects.create(nombre=nombre, tipo=tipo, huella_token=huella), token

    @classmethod
    def autenticar(cls, token: str) -> "Dispositivo | None":
        """Identifica al equipo activo y registra que se comunicó (TD-32)."""
        dispositivo = cls.objects.filter(huella_token=_huella(token), activo=True).first()
        if dispositivo is not None:
            ahora = reloj.ahora()
            cls.objects.filter(
                Q(ultima_comunicacion__isnull=True) | Q(ultima_comunicacion__lt=ahora - RESOLUCION),
                pk=dispositivo.pk,
            ).update(ultima_comunicacion=ahora)
        return dispositivo
