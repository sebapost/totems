"""API de sesión y de puesto del operador."""

from typing import Any

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accesos.models import Rol
from accesos.puestos import PuestoNoAutorizado, PuestoOcupado, puesto_en_uso
from accesos.roles import roles_de, tiene_rol
from atencion import puesto
from configuracion.models import Servicio, Ventanilla


def usuario_de(request: Request) -> User:
    usuario = request.user
    assert isinstance(usuario, User), "la vista exige un usuario autenticado"
    return usuario


class CredencialesIncorrectas(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Usuario o clave incorrectos."


class PuestoEnUsoPorOtro(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Otro operador está usando ese puesto."


class ConTurnoEnCurso(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Termine o devuelva el turno en curso antes de dejar el puesto."


class EsOperador(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return tiene_rol(request.user, Rol.OPERADOR)


class CredencialesSerializer(serializers.Serializer[None]):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class UsuarioSerializer(serializers.Serializer[User]):
    username = serializers.CharField()
    roles = serializers.SerializerMethodField()

    def get_roles(self, usuario: User) -> list[str]:
        return roles_de(usuario)


class CsrfView(APIView):
    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        datos = CredencialesSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        usuario = authenticate(request._request, **datos.validated_data)
        if not isinstance(usuario, User):
            raise CredencialesIncorrectas
        login(request._request, usuario)
        return Response(UsuarioSerializer(usuario).data)


class LogoutView(APIView):
    def post(self, request: Request) -> Response:
        """Cierra el puesto en uso y luego la sesión: el puesto no queda sin operador."""
        if isinstance(request.user, User):
            try:
                puesto.cerrar(request.user)
            except puesto.ConTurnoEnCurso as error:
                raise ConTurnoEnCurso from error
        logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class YoView(APIView):
    def get(self, request: Request) -> Response:
        return Response(UsuarioSerializer(usuario_de(request)).data)


class ServicioResumenSerializer(serializers.ModelSerializer[Servicio]):
    class Meta:
        model = Servicio
        fields = ["id", "prefijo", "nombre_publico"]


class PuestoSerializer(serializers.ModelSerializer[Ventanilla]):
    servicios = ServicioResumenSerializer(many=True)
    pausado = serializers.BooleanField(source="pausada", read_only=True)

    class Meta:
        model = Ventanilla
        fields = ["id", "nombre", "rotulo_publico", "servicios", "pausado"]


class PuestoAutorizadoSerializer(PuestoSerializer):
    en_uso = serializers.SerializerMethodField()

    class Meta(PuestoSerializer.Meta):
        fields = [*PuestoSerializer.Meta.fields, "en_uso"]

    def get_en_uso(self, ventanilla: Ventanilla) -> bool:
        en_uso: int | None = self.context["en_uso"]
        return ventanilla.pk == en_uso


class PuestosAutorizadosView(APIView):
    permission_classes = [EsOperador]

    def get(self, request: Request) -> Response:
        usuario = usuario_de(request)
        ventanillas = Ventanilla.objects.filter(autorizaciones__usuario=usuario).prefetch_related(
            "servicios"
        )
        actual = puesto_en_uso(usuario)
        contexto = {"en_uso": actual.pk if actual else None}
        return Response(PuestoAutorizadoSerializer(ventanillas, many=True, context=contexto).data)


class EleccionSerializer(serializers.Serializer[None]):
    ventanilla = serializers.IntegerField()


class PuestoEnUsoView(APIView):
    permission_classes = [EsOperador]

    def get(self, request: Request) -> Response:
        ventanilla = puesto_en_uso(usuario_de(request))
        if ventanilla is None:
            raise NotFound("No tiene un puesto en uso.")
        return Response(PuestoSerializer(ventanilla).data)

    def put(self, request: Request) -> Response:
        datos = EleccionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        try:
            ventanilla = puesto.abrir(usuario_de(request), datos.validated_data["ventanilla"])
        except PuestoNoAutorizado as error:
            raise PermissionDenied("No está autorizado para ese puesto.") from error
        except PuestoOcupado as error:
            raise PuestoEnUsoPorOtro from error
        except puesto.ConTurnoEnCurso as error:
            raise ConTurnoEnCurso from error
        return Response(PuestoSerializer(ventanilla).data)

    def delete(self, request: Request) -> Response:
        try:
            puesto.cerrar(usuario_de(request))
        except puesto.ConTurnoEnCurso as error:
            raise ConTurnoEnCurso from error
        return Response(status=status.HTTP_204_NO_CONTENT)
