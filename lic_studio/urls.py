from django.urls import path

from . import views

urlpatterns = [
    path("", views.lic_list, name="lic_list"),
    path("<int:pk>/", views.lic_project, name="lic_project"),
    path("<int:pk>/delete/", views.lic_delete, name="lic_delete"),
]
