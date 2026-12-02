"""Tótems y pantallas registrados en el servidor (TD-02). Ver docs/glosario.md."""

import hashlib
import secrets

from django.db import models


class TipoDispositivo(models.TextChoices):
    TOTEM = "totem", "Tótem"
    PANTALLA = "pantalla", "Pantalla informativa"


def _huella(token: str) -> str:
    # El token es aleatorio de 256 bits: SHA-256 basta, no hace falta un hash lento.
    return hashlib.sha256(token.encode()).hexdigest()


class Dispositivo(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    tipo = models.CharField(max_length=10, choices=TipoDispositivo.choices)
    huella_token = models.CharField(max_length=64, unique=True, editable=False)
    activo = models.BooleanField(default=True, editable=False)
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoDispositivo.values), name="dispositivo_tipo_valido"
            )
        ]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.get_tipo_display()})"

    @classmethod
    def registrar(cls, nombre: str, tipo: TipoDispositivo) -> tuple["Dispositivo", str]:
        """Crea el equipo y devuelve su token. El token no se puede recuperar después."""
        token = secrets.token_urlsafe(32)
        return cls.objects.create(nombre=nombre, tipo=tipo, huella_token=_huella(token)), token

    @classmethod
    def autenticar(cls, token: str) -> "Dispositivo | None":
        return cls.objects.filter(huella_token=_huella(token), activo=True).first()
