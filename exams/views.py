from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from accounts.views import get_role, scope_queryset
from .models import Exam, Marks


@login_required
def exams_list(request):
    exams = scope_queryset(Exam.objects.all(), request.user).select_related('course').order_by('-date', '-id')

    if get_role(request.user) == 'student':
        marks = Marks.objects.filter(student=request.user).select_related('exam', 'subject', 'student')
    else:
        marks = scope_queryset(Marks.objects.all(), request.user).select_related('exam', 'subject', 'student')

    return render(request, 'exams/exams_list.html', {
        'exams': exams,
        'marks': marks,
    })