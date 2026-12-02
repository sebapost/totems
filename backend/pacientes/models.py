"""Ficha de paciente (TD-14). En la etapa inicial solo guarda el RUT normalizado (sección 8)."""

from django.db import models

from pacientes.rut import Rut


class FichaPaciente(models.Model):
    rut = models.CharField(max_length=10, unique=True, editable=False)

    class Meta:
        verbose_name = "ficha de paciente"
        verbose_name_plural = "fichas de paciente"

    def __str__(self) -> str:
        return f"Ficha {self.pk}"

    @classmethod
    def para(cls, rut: Rut) -> "FichaPaciente":
        """Busca o crea la única ficha del RUT. Seguro ante emisiones simultáneas."""
        ficha, _ = cls.objects.get_or_create(rut=str(rut))
        return ficha
