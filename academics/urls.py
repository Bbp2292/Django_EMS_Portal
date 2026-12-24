from django.urls import path
from . import views

urlpatterns = [
    path('', views.academics_list, name='academics_list'),
]