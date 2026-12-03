from django.urls import path

from atencion import api, api_supervision

urlpatterns = [
    path("jornada/", api.JornadaView.as_view()),
    path("jornada/<int:pk>/cierre/", api.CierreView.as_view()),
    path("jornada/<int:pk>/indicadores/", api_supervision.IndicadoresView.as_view()),
    path("jornadas/", api_supervision.JornadasView.as_view()),
    path("operador/puesto/pausa/", api.PausaView.as_view()),
    path("operador/atencion/", api.PanelView.as_view()),
    path("operador/atencion/siguiente/", api.SiguienteView.as_view()),
    path("operador/atencion/<str:accion>/", api.AccionView.as_view()),
    path("supervision/", api_supervision.SupervisionView.as_view()),
    path(
        "supervision/turnos/<int:turno>/cancelacion/",
        api_supervision.CancelacionView.as_view(),
    ),
    path(
        "supervision/turnos/<int:turno>/reasignacion/",
        api_supervision.ReasignacionView.as_view(),
    ),
]
