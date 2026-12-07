from django.urls import path

from . import views

urlpatterns = [
    path("", views.painel, name="painel"),
    path("saude/", views.saude, name="saude"),
    path("familias/", views.familias, name="familias"),
    path("familias/<int:pk>/entrega/", views.registrar_entrega, name="registrar_entrega"),
    path("estoque/", views.estoque, name="estoque"),
    path("voluntarios/", views.voluntarios, name="voluntarios"),
    path("voluntarios/plantao/<int:pk>/remover/", views.remover_plantao, name="remover_plantao"),
    path("relatorios/", views.relatorios, name="relatorios"),
]
