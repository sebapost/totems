"""API de la jornada y de la atención en ventanilla."""

from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accesos.api import EsOperador, PuestoSerializer, usuario_de
from atencion import cierre, jornada, operacion, puesto
from atencion.models import Jornada
from atencion.operacion import Panel, ResumenServicio
from atencion.transiciones import Accion
from turnos.models import Turno


class JornadaSerializer(serializers.ModelSerializer[Jornada]):
    abierta_por = serializers.CharField(source="abierta_por.username")

    class Meta:
        model = Jornada
        fields = ["id", "dia", "abierta_en", "abierta_por", "cerrada_en"]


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


class Conflicto(APIException):
    status_code = status.HTTP_409_CONFLICT


class CierreView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        usuario = usuario_de(request)
        if not cierre.puede_cerrar(usuario):
            raise PermissionDenied("No tiene permiso para cerrar la jornada.")
        try:
            cerrada = cierre.cerrar(usuario, pk)
        except Jornada.DoesNotExist as error:
            raise NotFound("La jornada no existe.") from error
        except cierre.ConTurnosActivos as error:
            return Response(
                {
                    "detail": "Resuelva los turnos activos antes de cerrar la jornada.",
                    "turnos": [
                        {"id": t.pk, "codigo": t.codigo, "estado": t.estado} for t in error.turnos
                    ],
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(JornadaSerializer(cerrada).data)


class ServicioPanelSerializer(serializers.Serializer[ResumenServicio]):
    servicio = serializers.CharField(source="servicio.prefijo")
    nombre = serializers.CharField(source="servicio.nombre_publico")
    pendientes = serializers.IntegerField()
    espera_desde = serializers.DateTimeField(allow_null=True)


class TurnoEnCursoSerializer(serializers.ModelSerializer[Turno]):
    servicio = serializers.CharField(source="servicio.nombre_publico")

    class Meta:
        model = Turno
        fields = ["id", "codigo", "servicio", "estado", "preferencial", "emitido_en", "llamado_en"]


class PanelSerializer(serializers.Serializer[Panel]):
    puesto = PuestoSerializer()
    jornada = JornadaSerializer(allow_null=True)
    colas = ServicioPanelSerializer(source="servicios", many=True)
    turno = TurnoEnCursoSerializer(allow_null=True)
    puede_abrir_jornada = serializers.BooleanField()


def _panel(request: Request) -> Response:
    return Response(PanelSerializer(operacion.panel(usuario_de(request))).data)


def _traducir(error: Exception) -> APIException:
    match error:
        case operacion.SinPuesto():
            return Conflicto("Elija un puesto antes de atender.")
        case operacion.SinJornada():
            return Conflicto("No hay una jornada abierta.")
        case operacion.PuestoPausado():
            return Conflicto("Su puesto está en pausa.")
        case operacion.TurnoAjeno():
            return NotFound("El turno no está asignado a su puesto.")
        case _:
            return Conflicto("El estado del turno no permite esa acción.")


_ERRORES = (
    operacion.SinPuesto,
    operacion.SinJornada,
    operacion.PuestoPausado,
    operacion.TurnoAjeno,
    operacion.TransicionInvalida,
)


class PanelView(APIView):
    permission_classes = [EsOperador]

    def get(self, request: Request) -> Response:
        try:
            return _panel(request)
        except _ERRORES as error:
            raise _traducir(error) from error


class SiguienteView(APIView):
    permission_classes = [EsOperador]

    def post(self, request: Request) -> Response:
        try:
            operacion.solicitar_siguiente(usuario_de(request))
            return _panel(request)
        except _ERRORES as error:
            raise _traducir(error) from error


class AccionSerializer(serializers.Serializer[None]):
    turno = serializers.IntegerField()
    motivo = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")


class AccionView(APIView):
    permission_classes = [EsOperador]

    def post(self, request: Request, accion: str) -> Response:
        if accion not in Accion:
            raise NotFound("Acción desconocida.")
        datos = AccionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        motivo = datos.validated_data["motivo"].strip()
        if accion == Accion.DEVOLVER and not motivo:
            raise ValidationError({"motivo": "Indique el motivo de la devolución."})
        try:
            operacion.actuar(
                usuario_de(request), datos.validated_data["turno"], Accion(accion), motivo
            )
            return _panel(request)
        except _ERRORES as error:
            raise _traducir(error) from error


class PausaView(APIView):
    """POST pausa el puesto en uso; DELETE lo reanuda. Responden el panel actualizado."""

    permission_classes = [EsOperador]

    def post(self, request: Request) -> Response:
        try:
            puesto.pausar(usuario_de(request))
            return _panel(request)
        except _ERRORES as error:
            raise _traducir(error) from error

    def delete(self, request: Request) -> Response:
        try:
            puesto.reanudar(usuario_de(request))
            return _panel(request)
        except _ERRORES as error:
            raise _traducir(error) from error
