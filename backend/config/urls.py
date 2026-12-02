from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("accesos.urls")),
    path("api/", include("dispositivos.urls")),
    path("api/", include("flujos.urls")),
    path("api/", include("turnos.urls")),
    path("api/", include("atencion.urls")),
    path("api/", include("sala.urls")),
    path("api/esquema/", SpectacularAPIView.as_view(), name="esquema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="esquema")),
]
