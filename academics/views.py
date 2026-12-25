from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.views import get_role, scope_queryset
from .models import Course, Subject

User = get_user_model()


def _is_institution_admin(user):
    return bool(user.is_superuser or get_role(user) in ('superadmin', 'admin'))


@login_required
def academics_list(request):
    courses = (
        scope_queryset(Course.objects.all(), request.user)
        .prefetch_related('subjects', 'subjects__teacher')
        .order_by('name')
    )
    subjects = (
        scope_queryset(Subject.objects.all(), request.user)
        .select_related('course', 'teacher')
        .order_by('course__name', 'name')
    )
    teachers = scope_queryset(
        User.objects.filter(role__iexact='teacher'), request.user
    ).order_by('first_name', 'username')

    if request.method == 'POST':
        if not _is_institution_admin(request.user):
            messages.error(request, 'Sirf Institution Admin hi Course ya Subject manage kar sakta hai.')
            return redirect('academics_list')

        action = request.POST.get('action', '').strip()
        user_inst = getattr(request.user, 'institution', None)

        # 1. Naya Course (Class) add karo
        if action == 'add_course':
            name = request.POST.get('name', '').strip()
            description = request.POST.get('description', '').strip()
            if not name:
                messages.error(request, 'Course name required.')
                return redirect('academics_list')

            existing_course = scope_queryset(
                Course.objects.filter(name__iexact=name), request.user
            ).first()
            if existing_course:
                messages.warning(request, f'Course "{name}" pehle se exist karta hai.')
            else:
                Course.objects.create(
                    name=name,
                    institution=user_inst,
                    defaults={'description': description} if False else {},
                ) if False else Course.objects.create(
                    name=name,
                    description=description,
                    institution=user_inst,
                )
                messages.success(request, f'Course "{name}" added successfully.')
            return redirect('academics_list')

        # 2. Course (Class) edit karo
        elif action == 'edit_course':
            course_id = request.POST.get('course_id')
            name = request.POST.get('name', '').strip()
            description = request.POST.get('description', '').strip()
            course = courses.filter(id=course_id).first()

            if not course:
                messages.error(request, 'Course nahi mila ya aapke institution ka nahi hai.')
                return redirect('academics_list')
            if not name:
                messages.error(request, 'Course name blank nahi ho sakta.')
                return redirect('academics_list')

            course.name = name
            course.description = description
            course.save()
            messages.success(request, f'Course "{name}" updated successfully.')
            return redirect('academics_list')

        # 3. Course (Class) delete karo
        elif action == 'delete_course':
            course_id = request.POST.get('course_id')
            course = courses.filter(id=course_id).first()
            if course:
                cname = course.name
                course.delete()
                messages.success(request, f'Course "{cname}" deleted.')
            else:
                messages.error(request, 'Course nahi mila.')
            return redirect('academics_list')

        # 4. Naya Subject add karo
        elif action == 'add_subject':
            name = request.POST.get('name', '').strip()
            course_id = request.POST.get('course')
            teacher_id = request.POST.get('teacher') or None

            course = courses.filter(id=course_id).first()
            teacher = teachers.filter(id=teacher_id).first() if teacher_id else None

            if name and course:
                Subject.objects.create(name=name, course=course, teacher=teacher)
                messages.success(request, f'Subject "{name}" added to {course.name}.')
            else:
                messages.error(request, 'Subject name and Class required.')
            return redirect('academics_list')

        # 5. Subject edit karo
        elif action == 'edit_subject':
            subject_id = request.POST.get('subject_id')
            name = request.POST.get('name', '').strip()
            course_id = request.POST.get('course')
            teacher_id = request.POST.get('teacher') or None

            sub = subjects.filter(id=subject_id).first()
            course = courses.filter(id=course_id).first()
            teacher = teachers.filter(id=teacher_id).first() if teacher_id else None

            if not sub:
                messages.error(request, 'Subject nahi mila.')
                return redirect('academics_list')
            if not name or not course:
                messages.error(request, 'Subject name and Class required.')
                return redirect('academics_list')

            sub.name = name
            sub.course = course
            sub.teacher = teacher
            sub.save()
            messages.success(request, f'Subject "{name}" updated successfully.')
            return redirect('academics_list')

        # 6. Subject delete karo
        elif action == 'delete_subject':
            subject_id = request.POST.get('subject_id')
            sub = subjects.filter(id=subject_id).first()
            if sub:
                sname = sub.name
                sub.delete()
                messages.success(request, f'Subject "{sname}" deleted.')
            else:
                messages.error(request, 'Subject nahi mila.')
            return redirect('academics_list')

    context = {
        'courses': courses,
        'subjects': subjects,
        'teachers': teachers,
        'total_courses': courses.count(),
        'total_subjects': subjects.count(),
        'is_admin': _is_institution_admin(request.user),
    }
    return render(request, 'academics/academics_list.html', context)