from django.urls import path

from turnos import api

urlpatterns = [path("totem/emisiones/", api.EmisionView.as_view())]
