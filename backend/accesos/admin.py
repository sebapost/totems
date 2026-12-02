from django.contrib import admin

from accesos.models import AutorizacionPuesto


@admin.register(AutorizacionPuesto)
class AutorizacionPuestoAdmin(admin.ModelAdmin[AutorizacionPuesto]):
    list_display = ["usuario", "ventanilla", "en_uso"]
    list_filter = ["ventanilla", "en_uso"]
    search_fields = ["usuario__username", "ventanilla__nombre"]
    readonly_fields = ["en_uso"]
