"""API del tótem para obtener su recorrido."""

from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from dispositivos.api import EsTotem, dispositivo_de
from flujos.models import VersionFlujo


class VersionSerializer(serializers.ModelSerializer[VersionFlujo]):
    version = serializers.IntegerField(source="pk")
    flujo = serializers.CharField(source="flujo.nombre")

    class Meta:
        model = VersionFlujo
        fields = ["version", "flujo", "numero", "definicion"]


class FlujoDelTotemView(APIView):
    """Versión vigente del flujo del tótem. La SPA la conserva durante toda la sesión."""

    permission_classes = [EsTotem]

    def get(self, request: Request) -> Response:
        flujo = dispositivo_de(request).flujo
        version = flujo.version_vigente() if flujo else None
        if version is None:
            raise NotFound("El tótem no tiene un flujo publicado.")
        return Response(VersionSerializer(version).data)
