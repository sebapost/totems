"""Punto de entrada ASGI: HTTP para Django y WebSocket para las pantallas (Channels)."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Django debe iniciarse antes de importar código que use modelos.
django_asgi = get_asgi_application()

from channels.routing import ProtocolTypeRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

from sala.consumidores import PantallaConsumer  # noqa: E402

# Hoy el único WebSocket es el de las pantallas (/ws/pantalla/, ver deploy/Caddyfile).
application = ProtocolTypeRouter(
    {
        "http": django_asgi,
        "websocket": AllowedHostsOriginValidator(PantallaConsumer.as_asgi()),
    }
)
