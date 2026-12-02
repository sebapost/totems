"""API de los equipos. Cada equipo solo ve sus propios datos."""

from typing import Any

from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from dispositivos.models import Dispositivo, TipoDispositivo


class EsDispositivo(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return isinstance(request.auth, Dispositivo)


class EsTotem(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return isinstance(request.auth, Dispositivo) and request.auth.tipo == TipoDispositivo.TOTEM


class DispositivoSerializer(serializers.ModelSerializer[Dispositivo]):
    class Meta:
        model = Dispositivo
        fields = ["id", "nombre", "tipo"]


def dispositivo_de(request: Request) -> Dispositivo:
    dispositivo = request.auth
    assert isinstance(dispositivo, Dispositivo), "la vista exige un equipo autenticado"
    return dispositivo


class YoView(APIView):
    permission_classes = [EsDispositivo]

    def get(self, request: Request) -> Response:
        return Response(DispositivoSerializer(dispositivo_de(request)).data)


class DispositivoView(APIView):
    permission_classes = [EsDispositivo]

    def get(self, request: Request, pk: int) -> Response:
        dispositivo = dispositivo_de(request)
        if dispositivo.pk != pk:
            raise PermissionDenied("Un equipo solo consulta sus propios datos.")
        return Response(DispositivoSerializer(dispositivo).data)
