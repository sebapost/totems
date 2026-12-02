from django.contrib import admin

from configuracion.models import Cola, Servicio, Ventanilla


class ServicioEnCola(admin.TabularInline):
    model = Servicio
    extra = 0
    fields = ["prefijo", "nombre_publico", "habilitado"]
    show_change_link = True


@admin.register(Cola)
class ColaAdmin(admin.ModelAdmin):
    search_fields = ["nombre"]
    inlines = [ServicioEnCola]


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = [
        "prefijo",
        "nombre_publico",
        "cola",
        "hora_apertura",
        "hora_cierre",
        "habilitado",
    ]
    list_filter = ["habilitado", "cola"]
    list_editable = ["habilitado"]
    search_fields = ["prefijo", "nombre_publico"]


@admin.register(Ventanilla)
class VentanillaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "rotulo_publico"]
    search_fields = ["nombre", "rotulo_publico"]
    filter_horizontal = ["servicios"]
