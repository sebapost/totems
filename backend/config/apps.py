from django.contrib.admin.apps import AdminConfig


class AdminTurnos(AdminConfig):
    """Django Admin con el sitio propio (config.sitio_admin), que decide quién entra."""

    default_site = "config.sitio_admin.SitioAdmin"
