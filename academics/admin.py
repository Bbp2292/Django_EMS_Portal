from django.contrib import admin
from .models import Course, Subject


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'institution', 'created_at')
    list_filter = ('institution',)
    search_fields = ('name', 'description')
    ordering = ('name',)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'teacher')
    list_filter = ('course__institution', 'course', 'teacher')
    search_fields = ('name', 'course__name', 'teacher__username')
    ordering = ('course__name', 'name')