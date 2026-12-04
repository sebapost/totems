from typing import Any

from django.apps import AppConfig, apps
from django.db.models.signals import post_migrate


def _sincronizar_permisos(using: str = "default", **_: Any) -> None:
    # Los permisos de cada app se crean en su propio post_migrate; se crean
    # todos antes, porque las apps posteriores a accesos aún no los tienen.
    from django.contrib.auth.management import create_permissions

    from accesos import permisos

    for configuracion in apps.get_app_configs():
        create_permissions(configuracion, verbosity=0, using=using)
    permisos.sincronizar()


class AccesosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accesos"

    def ready(self) -> None:
        post_migrate.connect(_sincronizar_permisos, sender=self, dispatch_uid="permisos_por_rol")
