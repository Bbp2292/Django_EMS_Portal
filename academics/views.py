from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .models import Course, Subject

User = get_user_model()


@login_required
def academics_list(request):
    courses = Course.objects.prefetch_related('subjects', 'subjects__teacher').all().order_by('name')
    teachers = User.objects.filter(role__iexact='teacher').order_by('first_name', 'username')

    if request.method == 'POST':
        action = request.POST.get('action')

        # Naya Course (Class) add karo
        if action == 'add_course':
            name = request.POST.get('name', '').strip()
            if name:
                Course.objects.get_or_create(name=name)
                messages.success(request, f'Course "{name}" added successfully.')
            else:
                messages.error(request, 'Course name required .')
            return redirect('academics_list')

        # Naya Subject add karo
        elif action == 'add_subject':
            name = request.POST.get('name', '').strip()
            course_id = request.POST.get('course')
            teacher_id = request.POST.get('teacher') or None

            course = Course.objects.filter(id=course_id).first()
            teacher = User.objects.filter(id=teacher_id).first() if teacher_id else None

            if name and course:
                Subject.objects.create(name=name, course=course, teacher=teacher)
                messages.success(request, f'Subject "{name}" added to {course.name}.')
            else:
                messages.error(request, 'Subject name and Class required .')
            return redirect('academics_list')

    context = {
        'courses': courses,
        'teachers': teachers,
        'total_courses': courses.count(),
        'total_subjects': Subject.objects.count(),
    }
    return render(request, 'academics/academics_list.html', context)