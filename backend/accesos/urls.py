from django.urls import path

from accesos import api

urlpatterns = [
    path("auth/csrf/", api.CsrfView.as_view()),
    path("auth/login/", api.LoginView.as_view()),
    path("auth/logout/", api.LogoutView.as_view()),
    path("auth/yo/", api.YoView.as_view()),
    path("operador/puestos/", api.PuestosAutorizadosView.as_view()),
    path("operador/puesto/", api.PuestoEnUsoView.as_view()),
]
