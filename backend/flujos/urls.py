from django.urls import path

from flujos import api

urlpatterns = [path("totem/flujo/", api.FlujoDelTotemView.as_view())]
