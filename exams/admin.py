from django.contrib import admin
from .models import Exam, Marks


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'date', 'total_marks')
    list_filter = ('course', 'date')
    search_fields = ('name',)


@admin.register(Marks)
class MarksAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'subject', 'marks_obtained', 'grade')
    list_filter = ('exam', 'subject')
    search_fields = ('student__username', 'subject__name')