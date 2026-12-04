"""Permisos de Django Admin de cada rol (EETT §2, HU-14).

El código es la fuente: `sincronizar` los aplica a los grupos en cada `migrate`,
así un servidor nuevo y uno actualizado quedan iguales. Operador y supervisor no
usan el admin; sus capacidades se validan por rol en cada operación.
"""

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser, Group, Permission, User

from accesos.models import Rol
from accesos.roles import tiene_rol

TODAS = ("add", "change", "delete", "view")

# Catálogos que el administrador configura por completo.
CONFIGURACION = [
    "configuracion.cola",
    "configuracion.servicio",
    "configuracion.ventanilla",
    "accesos.autorizacionpuesto",
    "dispositivos.dispositivo",
    "flujos.flujo",
    "sala.vistasala",
]
# Registros que consulta sin modificar: la bitácora y lo que la origina.
CONSULTA = ["turnos.turno", "auditoria.evento", "atencion.jornada"]


def _permisos(modelo: str, acciones: tuple[str, ...]) -> set[str]:
    app, nombre = modelo.split(".")
    return {f"{app}.{accion}_{nombre}" for accion in acciones}


PERMISOS: dict[Rol, frozenset[str]] = {
    Rol.ADMINISTRADOR: frozenset(
        set().union(
            *(_permisos(m, TODAS) for m in CONFIGURACION),
            *(_permisos(m, ("view",)) for m in CONSULTA),
            # Cuentas: crea y edita, no borra (se desactivan para conservar la bitácora).
            _permisos("auth.user", ("add", "change", "view")),
            _permisos("auth.group", ("view",)),
        )
    ),
    Rol.SUPERVISOR: frozenset(),
    Rol.OPERADOR: frozenset(),
}


def sincronizar() -> None:
    """Deja cada grupo con exactamente los permisos de su rol. Repetirlo no cambia nada."""
    for rol, nombres in PERMISOS.items():
        grupo, _ = Group.objects.get_or_create(name=rol.value)
        permisos = [
            Permission.objects.get(content_type__app_label=app, codename=codigo)
            for app, codigo in (nombre.split(".") for nombre in sorted(nombres))
        ]
        grupo.permissions.set(permisos)


def puede_administrar(usuario: AbstractBaseUser | AnonymousUser) -> bool:
    """Entra al admin el superusuario o quien tiene el rol administrador, si está activo."""
    if not (isinstance(usuario, User) and usuario.is_active):
        return False
    return usuario.is_superuser or tiene_rol(usuario, Rol.ADMINISTRADOR)
