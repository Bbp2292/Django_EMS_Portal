from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from academics.models import Course, Subject
from accounts.views import get_role, scope_queryset
from .models import Exam, Marks

User = get_user_model()


def _is_institution_admin(user):
    return bool(user.is_superuser or get_role(user) in ('superadmin', 'admin'))


@login_required
def exams_list(request):
    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')
    subjects = (
        scope_queryset(Subject.objects.all(), request.user)
        .select_related('course')
        .order_by('course__name', 'name')
    )
    exams = (
        scope_queryset(Exam.objects.all(), request.user)
        .select_related('course')
        .order_by('course__name', '-date')
    )
    marks_qs = (
        scope_queryset(Marks.objects.all(), request.user)
        .select_related('student', 'exam', 'exam__course', 'subject')
        .order_by('exam__course__name', 'exam__name', 'student__first_name', 'student__username')
    )
    students = scope_queryset(
        User.objects.filter(role__iexact='student'), request.user
    ).order_by('first_name', 'username')

    # Class-wise filter (optional query param ?course=<id>)
    selected_course_id = request.GET.get('course', '').strip()
    if selected_course_id.isdigit():
        exams_filtered = exams.filter(course_id=int(selected_course_id))
        marks_filtered = marks_qs.filter(exam__course_id=int(selected_course_id))
    else:
        exams_filtered = exams
        marks_filtered = marks_qs

    if request.method == 'POST':
        if not _is_institution_admin(request.user):
            messages.error(request, 'Sirf Institution Admin hi Exams aur Marks manage kar sakta hai.')
            return redirect('exams_list')

        action = request.POST.get('action', '').strip()

        # 1. Create Exam
        if action == 'add_exam':
            name = request.POST.get('name', '').strip()
            course_id = request.POST.get('course')
            exam_date = request.POST.get('date')
            total_marks = request.POST.get('total_marks') or 100
            course = courses.filter(id=course_id).first()

            if name and course and exam_date:
                Exam.objects.create(
                    name=name,
                    course=course,
                    date=exam_date,
                    total_marks=total_marks,
                )
                messages.success(request, f'Exam "{name}" created for {course.name}.')
            else:
                messages.error(request, 'Exam title, class, aur date required hain.')
            return redirect('exams_list')

        # 2. Delete Exam
        elif action == 'delete_exam':
            exam = exams.filter(id=request.POST.get('exam_id')).first()
            if exam:
                ename = exam.name
                exam.delete()
                messages.success(request, f'Exam "{ename}" deleted.')
            return redirect('exams_list')

        # 3. Add / Publish Marks
        elif action == 'add_marks':
            exam = exams.filter(id=request.POST.get('exam')).first()
            subject = subjects.filter(id=request.POST.get('subject')).first()
            student = students.filter(id=request.POST.get('student')).first()
            marks_obtained = request.POST.get('marks_obtained')
            grade = request.POST.get('grade', '').strip()

            if exam and subject and student and marks_obtained != '':
                Marks.objects.create(
                    exam=exam,
                    subject=subject,
                    student=student,
                    marks_obtained=marks_obtained,
                    grade=grade,
                )
                messages.success(request, f'Marks added for {student.username} ({exam.name}).')
            else:
                messages.error(request, 'Exam, subject, student aur marks required hain.')
            return redirect('exams_list')

        # 4. Edit Marks
        elif action == 'edit_marks':
            mark = marks_qs.filter(id=request.POST.get('marks_id')).first()
            if mark:
                mark.marks_obtained = request.POST.get('marks_obtained', mark.marks_obtained)
                mark.grade = request.POST.get('grade', '').strip()
                mark.save()
                messages.success(request, f'Marks updated for {mark.student.username}.')
            return redirect('exams_list')

        # 5. Delete Marks
        elif action == 'delete_marks':
            mark = marks_qs.filter(id=request.POST.get('marks_id')).first()
            if mark:
                mark.delete()
                messages.success(request, 'Marks record deleted.')
            return redirect('exams_list')

    # Group Exams & Marks class-wise for structured display
    class_wise_data = []
    for c in courses:
        c_exams = [e for e in exams_filtered if e.course_id == c.id]
        c_marks = [m for m in marks_filtered if m.exam.course_id == c.id]
        if not selected_course_id or str(c.id) == selected_course_id:
            class_wise_data.append({
                'course': c,
                'exams': c_exams,
                'marks': c_marks,
                'exam_count': len(c_exams),
                'marks_count': len(c_marks),
            })

    context = {
        'courses': courses,
        'subjects': subjects,
        'exams': exams,
        'marks_list': marks_filtered,
        'students': students,
        'class_wise_data': class_wise_data,
        'selected_course_id': selected_course_id,
        'is_admin': _is_institution_admin(request.user),
    }
    return render(request, 'exams/exams_list.html', context)