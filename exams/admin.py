from django.contrib import admin
from .models import Exam, Marks


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'date', 'total_marks', 'institution')
    list_filter = ('institution', 'course', 'date')
    search_fields = ('name', 'course__name')
    date_hierarchy = 'date'
    ordering = ('-date',)


@admin.register(Marks)
class MarksAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'subject', 'marks_obtained', 'grade', 'institution')
    list_filter = ('institution', 'exam', 'subject')
    search_fields = ('student__username', 'student__first_name', 'exam__name', 'subject__name')
    ordering = ('-exam__date', 'student__username')