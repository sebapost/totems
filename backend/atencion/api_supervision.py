"""API del supervisor: vista general (TD-26)."""

from datetime import timedelta
from typing import Any

from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accesos.api import usuario_de
from accesos.models import Rol
from accesos.roles import tiene_rol
from atencion import indicadores, supervision
from atencion.api import Conflicto, JornadaSerializer
from atencion.models import Jornada
from configuracion.models import Cola, Servicio, Ventanilla
from turnos.models import Turno

TURNO_CAMBIO = "El turno cambió de estado o de puesto. Actualice la vista."


class EsSupervisor(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return tiene_rol(request.user, Rol.SUPERVISOR)


class ServicioSupervisionSerializer(serializers.ModelSerializer[Servicio]):
    servicio = serializers.CharField(source="prefijo")
    nombre = serializers.CharField(source="nombre_publico")
    pendientes = serializers.IntegerField()
    espera_desde = serializers.DateTimeField(allow_null=True)

    class Meta:
        model = Servicio
        fields = ["servicio", "nombre", "pendientes", "espera_desde"]


class ColaSupervisionSerializer(serializers.ModelSerializer[Cola]):
    servicios = ServicioSupervisionSerializer(many=True)

    class Meta:
        model = Cola
        fields = ["id", "nombre", "servicios"]


class TurnoDePuestoSerializer(serializers.ModelSerializer[Turno]):
    class Meta:
        model = Turno
        fields = ["id", "codigo", "estado"]


class PuestoSupervisionSerializer(serializers.Serializer[supervision.Puesto]):
    id = serializers.IntegerField(source="ventanilla.pk")
    nombre = serializers.CharField(source="ventanilla.nombre")
    rotulo = serializers.CharField(source="ventanilla.rotulo_publico")
    estado = serializers.CharField()
    servicios = serializers.SerializerMethodField()
    operador = serializers.CharField(allow_null=True)
    turno = TurnoDePuestoSerializer(allow_null=True)

    def get_servicios(self, puesto: supervision.Puesto) -> list[str]:
        return [s.prefijo for s in puesto.ventanilla.servicios.all()]


class VentanillaBreveSerializer(serializers.ModelSerializer[Ventanilla]):
    class Meta:
        model = Ventanilla
        fields = ["id", "nombre"]


class TurnoActivoSerializer(serializers.ModelSerializer[Turno]):
    servicio = serializers.CharField(source="servicio.prefijo")
    ventanilla = VentanillaBreveSerializer(allow_null=True)

    class Meta:
        model = Turno
        fields = [
            "id",
            "codigo",
            "servicio",
            "estado",
            "ventanilla",
            "preferencial",
            "emitido_en",
            "llamado_en",
        ]


class EquipoSerializer(serializers.Serializer[supervision.Equipo]):
    id = serializers.IntegerField(source="dispositivo.pk")
    nombre = serializers.CharField(source="dispositivo.nombre")
    tipo = serializers.CharField(source="dispositivo.tipo")
    activo = serializers.BooleanField(source="dispositivo.activo")
    ultima_comunicacion = serializers.DateTimeField(
        source="dispositivo.ultima_comunicacion", allow_null=True
    )
    conexion = serializers.CharField()


class VistaSerializer(serializers.Serializer[supervision.Vista]):
    generado_en = serializers.DateTimeField()
    jornada = JornadaSerializer(allow_null=True)
    colas = ColaSupervisionSerializer(many=True)
    puestos = PuestoSupervisionSerializer(many=True)
    turnos = TurnoActivoSerializer(many=True)
    equipos = EquipoSerializer(many=True)


class SupervisionView(APIView):
    permission_classes = [EsSupervisor]

    def get(self, request: Request) -> Response:
        return _vista()


def _vista() -> Response:
    return Response(VistaSerializer(supervision.vista()).data)


class ReasignacionSerializer(serializers.Serializer[None]):
    desde = serializers.IntegerField()
    hacia = serializers.IntegerField()
    motivo = serializers.CharField(max_length=200, allow_blank=True)


class ReasignacionView(APIView):
    """Responde la vista actualizada, como la ventanilla responde su panel."""

    permission_classes = [EsSupervisor]

    def post(self, request: Request, turno: int) -> Response:
        datos = ReasignacionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        motivo = datos.validated_data["motivo"].strip()
        if not motivo:
            raise ValidationError({"motivo": "Indique el motivo de la reasignación."})
        try:
            supervision.reasignar(
                usuario_de(request),
                turno,
                datos.validated_data["desde"],
                datos.validated_data["hacia"],
                motivo,
            )
        except Turno.DoesNotExist as error:
            raise NotFound("El turno no existe.") from error
        except supervision.TurnoCambio as error:
            raise Conflicto(TURNO_CAMBIO) from error
        except supervision.DestinoInelegible as error:
            raise Conflicto(
                f"{error.ventanilla.nombre} no puede recibir el turno: debe atender el servicio, "
                "estar abierta, sin pausa y libre."
            ) from error
        return _vista()


class CancelacionSerializer(serializers.Serializer[None]):
    motivo = serializers.CharField(max_length=200, allow_blank=True)


class CancelacionView(APIView):
    permission_classes = [EsSupervisor]

    def post(self, request: Request, turno: int) -> Response:
        datos = CancelacionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        motivo = datos.validated_data["motivo"].strip()
        if not motivo:
            raise ValidationError({"motivo": "Indique el motivo de la cancelación."})
        try:
            supervision.cancelar(usuario_de(request), turno, motivo)
        except Turno.DoesNotExist as error:
            raise NotFound("El turno no existe.") from error
        except supervision.TurnoCambio as error:
            raise Conflicto(TURNO_CAMBIO) from error
        return _vista()


def _segundos(duracion: timedelta | None) -> int | None:
    return None if duracion is None else round(duracion.total_seconds())


class IndicadoresView(APIView):
    """Conteos y tiempos (en segundos) por servicio de una jornada (TD-29)."""

    permission_classes = [EsSupervisor]

    def get(self, request: Request, pk: int) -> Response:
        jornada = Jornada.objects.select_related("abierta_por").filter(pk=pk).first()
        if jornada is None:
            raise NotFound("La jornada no existe.")
        nombres = dict(Servicio.objects.values_list("prefijo", "nombre_publico"))
        filas = [
            {
                "servicio": fila.servicio,
                "nombre": nombres[fila.servicio],
                "emitidos": fila.emitidos,
                "atendidos": fila.atendidos,
                "ausentes": fila.ausentes,
                "cancelados": fila.cancelados,
                "hasta_llamado_s": _segundos(fila.hasta_llamado),
                "hasta_inicio_s": _segundos(fila.hasta_inicio),
                "atencion_s": _segundos(fila.atencion),
            }
            for fila in indicadores.de_la_jornada(jornada)
        ]
        return Response({"jornada": JornadaSerializer(jornada).data, "servicios": filas})


class JornadasView(APIView):
    """Las 30 jornadas más recientes, para consultar sus indicadores."""

    permission_classes = [EsSupervisor]

    def get(self, request: Request) -> Response:
        recientes = Jornada.objects.select_related("abierta_por")[:30]
        return Response(JornadaSerializer(recientes, many=True).data)
