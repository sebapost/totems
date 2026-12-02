from django.urls import path

from dispositivos import api

urlpatterns = [
    path("dispositivos/yo/", api.YoView.as_view()),
    path("dispositivos/<int:pk>/", api.DispositivoView.as_view()),
]
