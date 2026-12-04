"""Los grupos de rol quedan con exactamente los permisos declarados (accesos.permisos)."""

import pytest
from django.contrib.auth.models import Group, Permission

from accesos.models import Rol
from accesos.permisos import PERMISOS, sincronizar

pytestmark = pytest.mark.django_db


def del_grupo(rol: Rol) -> set[str]:
    grupo = Group.objects.get(name=rol.value)
    return {f"{p.content_type.app_label}.{p.codename}" for p in grupo.permissions.all()}


def test_migrate_deja_cada_rol_con_sus_permisos() -> None:
    for rol in Rol:
        assert del_grupo(rol) == PERMISOS[rol]


def test_el_administrador_consulta_la_bitacora_sin_modificarla() -> None:
    assert "auditoria.view_evento" in PERMISOS[Rol.ADMINISTRADOR]
    assert not {"auditoria.change_evento", "auth.delete_user"} & PERMISOS[Rol.ADMINISTRADOR]


def test_repetir_corrige_cambios_manuales_y_no_duplica() -> None:
    grupo = Group.objects.get(name=Rol.OPERADOR.value)
    grupo.permissions.add(Permission.objects.get(codename="delete_turno"))
    Group.objects.filter(name=Rol.SUPERVISOR.value).delete()

    sincronizar()
    sincronizar()

    assert del_grupo(Rol.OPERADOR) == set()
    assert del_grupo(Rol.SUPERVISOR) == set()
    assert Group.objects.filter(name__in=[r.value for r in Rol]).count() == 3
