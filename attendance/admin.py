from django.contrib import admin
from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'date', 'lecture', 'status', 'institution')
    list_filter = ('institution', 'status', 'lecture', 'date', 'subject__course')
    search_fields = ('student__username', 'student__first_name', 'subject__name')
    date_hierarchy = 'date'
    ordering = ('-date', '-lecture')