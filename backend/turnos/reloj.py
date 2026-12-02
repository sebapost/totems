"""Hora del servidor. Las pruebas la reemplazan para controlar el reloj (sección 18.1)."""

from datetime import datetime

from django.utils import timezone


def ahora() -> datetime:
    return timezone.now()
