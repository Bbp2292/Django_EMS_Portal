from django.urls import path
from . import views

urlpatterns = [
    path('', views.attendance_list, name='attendance_list'),
    path('my-attendance/', views.student_attendance, name='student_attendance'),
]