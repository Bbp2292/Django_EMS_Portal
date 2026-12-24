from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'student_class', 'course', 'phone', 'is_staff', 'is_active')
    list_filter = ('role', 'student_class', 'course', 'is_staff', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'phone')

    fieldsets = UserAdmin.fieldsets + (
        ('EMS Role & Class', {'fields': ('role', 'student_class', 'course', 'phone')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('EMS Role & Class', {'fields': ('role', 'student_class', 'course', 'phone', 'email')}),
    )