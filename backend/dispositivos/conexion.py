"""Estado de conexión de un equipo según su última comunicación (TD-32).

Las SPA de tótem y pantalla consultan `/api/dispositivos/yo/` cada minuto
(latido). Tres latidos perdidos dejan al equipo sin comunicación.
"""

from datetime import datetime, timedelta

from django.db.models import TextChoices

LIMITE = timedelta(minutes=3)
# Solo se escribe la hora si la registrada es más antigua que esto.
RESOLUCION = timedelta(seconds=30)


class Conexion(TextChoices):
    EN_LINEA = "en_linea", "En línea"
    SIN_COMUNICACION = "sin_comunicacion", "Sin comunicación"
    NUNCA = "nunca", "Nunca se ha conectado"


def conexion(ultima: datetime | None, ahora: datetime) -> Conexion:
    if ultima is None:
        return Conexion.NUNCA
    return Conexion.EN_LINEA if ahora - ultima <= LIMITE else Conexion.SIN_COMUNICACION
