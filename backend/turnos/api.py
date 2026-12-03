"""API de emisión del tótem."""

from typing import Any

from rest_framework import serializers, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from dispositivos.api import EsTotem, dispositivo_de
from turnos.emision import (
    DestinoNoDisponible,
    PedidoDeEmision,
    ServicioNoDisponible,
    VersionAjena,
    emitir,
)
from turnos.models import Turno
from turnos.solicitud import DatosInvalidos, RutaInvalida


class Conflicto(APIException):
    status_code = status.HTTP_409_CONFLICT


class PedidoSerializer(serializers.Serializer[PedidoDeEmision]):
    clave = serializers.UUIDField()
    version = serializers.IntegerField()
    ruta = serializers.ListField(child=serializers.CharField(), allow_empty=True)
    datos = serializers.DictField(child=serializers.CharField(allow_blank=True), required=False)

    def create(self, validated_data: dict[str, Any]) -> PedidoDeEmision:
        return PedidoDeEmision(**{"datos": {}, **validated_data})


class TicketSerializer(serializers.ModelSerializer[Turno]):
    """Lo que muestra el tótem y se imprime. Sin datos del paciente."""

    servicio = serializers.CharField(source="servicio.nombre_publico")
    ventanilla = serializers.CharField(source="ventanilla_fija.rotulo_publico", default=None)

    class Meta:
        model = Turno
        fields = ["codigo", "servicio", "emitido_en", "ventanilla"]


class EmisionView(APIView):
    permission_classes = [EsTotem]

    def post(self, request: Request) -> Response:
        datos = PedidoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        try:
            turno, creado = emitir(dispositivo_de(request), datos.save())
        except RutaInvalida as error:
            raise ValidationError({"ruta": str(error)}) from error
        except DatosInvalidos as error:
            raise ValidationError({"campos": error.campos}) from error
        except VersionAjena as error:
            raise Conflicto("La versión del recorrido no corresponde a este tótem.") from error
        except DestinoNoDisponible as error:
            raise Conflicto(
                f"{error.ventanilla.rotulo_publico} no está atendiendo en este momento. "
                "Elija otra opción."
            ) from error
        except ServicioNoDisponible as error:
            raise Conflicto("El servicio no está disponible en este momento.") from error
        estado = status.HTTP_201_CREATED if creado else status.HTTP_200_OK
        return Response(TicketSerializer(turno).data, status=estado)
