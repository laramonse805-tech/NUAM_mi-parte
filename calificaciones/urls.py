from django.urls import path

from calificaciones import views

app_name = "calificaciones"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("ingreso/", views.ingreso, name="ingreso"),
]
