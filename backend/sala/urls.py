from django.urls import path

from sala import api

urlpatterns = [path("pantalla/estado/", api.EstadoView.as_view())]
