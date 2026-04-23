from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('api/config/', views.update_config, name='update_config'),
]