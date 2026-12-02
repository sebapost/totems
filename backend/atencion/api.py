"""API de la jornada y de la atención en ventanilla."""

from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accesos.api import usuario_de
from atencion import jornada
from atencion.models import Jornada


class JornadaSerializer(serializers.ModelSerializer[Jornada]):
    abierta_por = serializers.CharField(source="abierta_por.username")

    class Meta:
        model = Jornada
        fields = ["id", "dia", "abierta_en", "abierta_por"]


class JornadaView(APIView):
    def get(self, request: Request) -> Response:
        activa = jornada.activa()
        if activa is None:
            raise NotFound("No hay una jornada abierta.")
        return Response(JornadaSerializer(activa).data)

    def post(self, request: Request) -> Response:
        usuario = usuario_de(request)
        if not jornada.puede_abrir(usuario):
            raise PermissionDenied("No tiene permiso para abrir la jornada.")
        activa, abierta = jornada.abrir(usuario)
        estado = status.HTTP_201_CREATED if abierta else status.HTTP_200_OK
        return Response(JornadaSerializer(activa).data, status=estado)
