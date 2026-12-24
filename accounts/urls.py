from django.urls import path
from . import views

urlpatterns = [
    # Home & Authentication
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Role-based Dashboards
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/teacher/', views.teacher_dashboard, name='teacher_dashboard'),
    path('dashboard/student/', views.student_dashboard, name='student_dashboard'),
    path('dashboard/parent/', views.parent_dashboard, name='parent_dashboard'),
    path('student/profile/', views.student_profile, name='student_profile'),
    # path('login/parent/', views.parent_login, name='parent_login'),
    # path('logout/parent/', views.parent_logout, name='parent_logout'),
    path('dashboard/parent/', views.parent_dashboard, name='parent_dashboard'),
    # Teacher Direct Actions
    path('teacher/mark-attendance/', views.teacher_mark_attendance, name='teacher_mark_attendance'),
    path('teacher/add-student/', views.teacher_add_student, name='teacher_add_student'),
    path('teacher/add-marks/', views.teacher_add_marks, name='teacher_add_marks'),    path('teacher/add-student/', views.teacher_add_student, name='teacher_add_student'),
    path('teacher/import-students/', views.teacher_import_students, name='teacher_import_students'),

]