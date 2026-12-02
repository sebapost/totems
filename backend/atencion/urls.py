from django.urls import path

from atencion import api

urlpatterns = [path("jornada/", api.JornadaView.as_view())]
