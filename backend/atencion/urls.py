from django.urls import path

from atencion import api

urlpatterns = [
    path("jornada/", api.JornadaView.as_view()),
    path("operador/puesto/pausa/", api.PausaView.as_view()),
    path("operador/atencion/", api.PanelView.as_view()),
    path("operador/atencion/siguiente/", api.SiguienteView.as_view()),
    path("operador/atencion/<str:accion>/", api.AccionView.as_view()),
]
