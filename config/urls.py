from django.contrib.auth import views as auth_views
from django.urls import include, path

from config.views import inicio, live, pendiente

urlpatterns = [
    path("health/live/", live, name="health-live"),
    path("", inicio, name="inicio"),
    path("ingresar/", auth_views.LoginView.as_view(template_name="login.html", redirect_authenticated_user=True), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("calificaciones/", include("calificaciones.urls")),
    path("carga-masiva/", pendiente, {"seccion": "carga", "titulo": "Carga masiva CSV"}, name="pendiente-carga"),
    path("historico/", pendiente, {"seccion": "historico", "titulo": "Consulta histórica"}, name="pendiente-historico"),
    path("registro-cambios/", pendiente, {"seccion": "log", "titulo": "Registro de cambios"}, name="pendiente-log"),
]
