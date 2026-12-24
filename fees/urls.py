from django.urls import path
from . import views

urlpatterns = [
    path('', views.fees_list, name='fees_list'),
    path('toggle/<int:fee_id>/', views.toggle_fee_status, name='toggle_fee_status'),
    path('send-pending-emails/', views.send_fee_reminder_emails, name='send_fee_reminder_emails'),
    ]