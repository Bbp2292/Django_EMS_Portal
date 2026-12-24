from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Exam, Marks


@login_required
def exams_list(request):
    exams = Exam.objects.select_related('course').all()
    if request.user.role == 'student':
        marks = Marks.objects.filter(student=request.user).select_related('exam', 'subject', 'student')
    else:
        marks = Marks.objects.select_related('exam', 'subject', 'student').all()

    return render(request, 'exams/exams_list.html', {
        'exams': exams,
        'marks': marks,
    })