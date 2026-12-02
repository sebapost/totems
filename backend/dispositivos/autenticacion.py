"""Autenticación de equipos con el encabezado `Authorization: Dispositivo <token>`."""

from django.contrib.auth.models import AnonymousUser
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from dispositivos.models import Dispositivo

PALABRA = b"dispositivo"


class AutenticacionDispositivo(BaseAuthentication):
    """Deja el equipo en `request.auth` y un usuario anónimo en `request.user`.

    Así un equipo nunca cumple los permisos de la API de usuarios.
    """

    def authenticate(self, request: Request) -> tuple[AnonymousUser, Dispositivo] | None:
        partes = get_authorization_header(request).split()
        if not partes or partes[0].lower() != PALABRA:
            return None
        if len(partes) != 2:
            raise AuthenticationFailed("Encabezado de dispositivo mal formado.")
        dispositivo = Dispositivo.autenticar(partes[1].decode("latin-1"))
        if dispositivo is None:
            raise AuthenticationFailed("Dispositivo desconocido o revocado.")
        return AnonymousUser(), dispositivo
