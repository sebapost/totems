"""Estado de la pantalla por REST. Cada pantalla consulta solo su vista."""

from typing import Any

from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from dispositivos.api import dispositivo_de
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.estado import EstadoSala, Llamado, Proximos, estado_de
from sala.models import VistaSala


class EsPantalla(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return (
            isinstance(request.auth, Dispositivo) and request.auth.tipo == TipoDispositivo.PANTALLA
        )


class LlamadoSerializer(serializers.Serializer[Llamado]):
    codigo = serializers.CharField()
    destino = serializers.CharField()
    llamado_en = serializers.DateTimeField()


class ProximosSerializer(serializers.Serializer[Proximos]):
    cola = serializers.CharField()
    codigos = serializers.ListField(child=serializers.CharField())


class EstadoSalaSerializer(serializers.Serializer[EstadoSala]):
    llamados = LlamadoSerializer(many=True)
    proximos = ProximosSerializer(many=True)
    historial = LlamadoSerializer(many=True)
    generado_en = serializers.DateTimeField()


class EstadoView(APIView):
    permission_classes = [EsPantalla]

    def get(self, request: Request) -> Response:
        vista = VistaSala.objects.filter(dispositivo=dispositivo_de(request)).first()
        if vista is None:
            raise NotFound("Esta pantalla aún no tiene colas configuradas.")
        return Response(EstadoSalaSerializer(estado_de(vista)).data)
