from typing import Any

from django import forms
from django.contrib import admin, messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import URLPattern, path, reverse
from django.utils.html import format_html

from configuracion.models import Servicio, Ventanilla
from flujos.definicion import DefinicionInvalida, leer_definicion
from flujos.models import Flujo, VersionFlujo
from flujos.publicacion import PublicacionRechazada, publicar


class FlujoForm(forms.ModelForm[Flujo]):
    class Meta:
        model = Flujo
        fields = ["nombre", "borrador"]
        widgets = {"borrador": forms.Textarea(attrs={"rows": 30, "cols": 100})}

    def clean_borrador(self) -> Any:
        borrador = self.cleaned_data["borrador"]
        try:
            leer_definicion(borrador)
        except DefinicionInvalida as error:
            raise forms.ValidationError(str(error)) from error
        return borrador


class VersionEnFlujo(admin.TabularInline[VersionFlujo, Flujo]):
    model = VersionFlujo
    extra = 0
    fields = readonly_fields = ("numero", "publicada_en", "publicada_por")
    can_delete = False

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(Flujo)
class FlujoAdmin(admin.ModelAdmin[Flujo]):
    form = FlujoForm
    list_display = ["nombre", "version_publicada", "totems", "previsualizar"]
    actions = ["publicar"]
    inlines = [VersionEnFlujo]

    @admin.display(description="Versión publicada")
    def version_publicada(self, flujo: Flujo) -> str:
        vigente = flujo.version_vigente()
        return f"v{vigente.numero}" if vigente else "—"

    @admin.display(description="Tótems")
    def totems(self, flujo: Flujo) -> str:
        return ", ".join(flujo.totems.values_list("nombre", flat=True)) or "—"

    @admin.display(description="Borrador")
    def previsualizar(self, flujo: Flujo) -> str:
        url = reverse("admin:flujos_flujo_previsualizar", args=[flujo.pk])
        return format_html('<a href="{}">Previsualizar</a>', url)

    @admin.action(
        description="Publicar el borrador de los flujos seleccionados", permissions=["change"]
    )
    def publicar(self, request: HttpRequest, flujos: QuerySet[Flujo]) -> None:
        assert isinstance(request.user, User)
        for flujo in flujos:
            try:
                version = publicar(flujo.pk, request.user)
            except PublicacionRechazada as rechazo:
                for error in rechazo.errores:
                    self.message_user(request, f"{flujo}: {error}", messages.ERROR)
            else:
                self.message_user(
                    request, f"{flujo}: publicada v{version.numero}.", messages.SUCCESS
                )

    def get_urls(self) -> list[URLPattern]:
        propia = path(
            "<int:pk>/previsualizar/",
            self.admin_site.admin_view(self.vista_previa),
            name="flujos_flujo_previsualizar",
        )
        return [propia, *super().get_urls()]

    def vista_previa(self, request: HttpRequest, pk: int) -> HttpResponse:
        if not self.has_view_permission(request):
            raise PermissionDenied
        flujo = get_object_or_404(Flujo, pk=pk)
        contexto: dict[str, Any] = {
            **self.admin_site.each_context(request),
            "flujo": flujo,
            "opts": Flujo._meta,
            "title": f"Previsualizar «{flujo}»",
            "servicios": dict(Servicio.objects.values_list("prefijo", "nombre_publico")),
            "ventanillas": dict(Ventanilla.objects.values_list("nombre", "rotulo_publico")),
        }
        try:
            contexto["definicion"] = leer_definicion(flujo.borrador)
        except DefinicionInvalida as error:
            contexto["error"] = str(error)
        return TemplateResponse(request, "admin/flujos/flujo/previsualizar.html", contexto)
