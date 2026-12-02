from django.contrib.auth.models import AbstractBaseUser, AnonymousUser, Group, User

from accesos.models import Rol


def asignar_rol(usuario: User, rol: Rol) -> None:
    grupo, _ = Group.objects.get_or_create(name=rol.value)
    usuario.groups.add(grupo)


def roles_de(usuario: User) -> list[str]:
    nombres = set(usuario.groups.values_list("name", flat=True))
    return [rol.value for rol in Rol if rol.value in nombres]


def tiene_rol(usuario: AbstractBaseUser | AnonymousUser, rol: Rol) -> bool:
    return (
        isinstance(usuario, User)
        and usuario.is_active
        and usuario.groups.filter(name=rol.value).exists()
    )
