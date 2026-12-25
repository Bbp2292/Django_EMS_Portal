from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Institution, User


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ('name', 'institution_type', 'code', 'created_at')
    list_filter = ('institution_type',)
    search_fields = ('name', 'code', 'address')
    ordering = ('name',)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'first_name', 'last_name', 'role', 'institution', 'course', 'is_staff')
    list_filter = ('role', 'institution', 'course', 'is_staff', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'phone')
    fieldsets = UserAdmin.fieldsets + (
        ('EMS Details', {
            'fields': ('role', 'institution', 'phone', 'course', 'student_class', 'parent'),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('EMS Details', {
            'fields': ('role', 'institution', 'phone', 'course', 'student_class', 'parent'),
        }),
    )