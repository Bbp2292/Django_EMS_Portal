import csv
import io
import json
from collections import defaultdict
from datetime import date, datetime
from django.db import IntegrityError
import openpyxl
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from academics.models import Course, Subject
from attendance.models import Attendance
from exams.models import Exam, Marks
from fees.models import FeePayment
from .models import Institution, User


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def get_role(user):
    return (getattr(user, 'role', '') or '').strip().lower()


def has_field(model, field_name):
    return any(f.name == field_name for f in model._meta.get_fields())


def scope_queryset(qs, user):
    """Logged-in user ke institution ka hi data return karega (Superuser bina institution ke sab dekh sakta hai)."""
    inst = getattr(user, 'institution', None)
    if not inst:
        if user.is_superuser or get_role(user) == 'superadmin':
            return qs
        return qs.none()

    model = qs.model
    if has_field(model, 'institution'):
        return qs.filter(institution=inst)
    if has_field(model, 'student'):
        return qs.filter(student__institution=inst)
    if has_field(model, 'course') and has_field(Course, 'institution'):
        return qs.filter(course__institution=inst)
    return qs


def redirect_by_role(user):
    role = get_role(user)
    if user.is_superuser or role in ('superadmin', 'admin'):
        return redirect('admin_dashboard')
    elif role == 'teacher':
        return redirect('teacher_dashboard')
    elif role == 'student':
        return redirect('student_dashboard')
    elif role == 'parent':
        return redirect('parent_dashboard')
    return redirect('home')


# ==========================================
# HOME & AUTHENTICATION
# ==========================================

def home(request):
    context = {
        'total_institutions': Institution.objects.count(),
        'total_students': User.objects.filter(role__iexact='student').count(),
        'total_teachers': User.objects.filter(role__iexact='teacher').count(),
        'total_courses': Course.objects.count(),
        'total_subjects': Subject.objects.count(),
    }
    return render(request, 'accounts/home.html', context)


def register_institution(request):
    """Naya School/College aur uska pehla Admin create karna."""
    if request.method == 'POST':
        inst_name = request.POST.get('inst_name', '').strip()
        inst_type = request.POST.get('inst_type', 'school').strip().lower()
        inst_code = request.POST.get('inst_code', '').strip().upper()
        address = request.POST.get('address', '').strip()
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        if not inst_name or not inst_code or not username or not password:
            messages.error(request, 'Saari required fields fill karein.')
            return redirect('register_institution')

        if Institution.objects.filter(code__iexact=inst_code).exists():
            messages.error(request, 'Yeh Institution Code pehle se registered hai.')
            return redirect('register_institution')

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Yeh username pehle se use ho chuka hai.')
            return redirect('register_institution')

        institution = Institution.objects.create(
            name=inst_name,
            institution_type=inst_type if inst_type in ('school', 'college') else 'school',
            code=inst_code,
            address=address,
        )
        User.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=password,
            role='admin',
            institution=institution,
        )
        messages.success(request, f'{inst_name} aur uska Admin account create ho gaya! Ab login karo.')
        return redirect('login')

    return render(request, 'accounts/register_institution.html')


def login_view(request):
    if request.method == 'POST':
        selected_role = request.POST.get('role', '').strip().lower()
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # 1. Parent Tab -> Student ke name / username / email + password se Parent Dashboard
        if selected_role == 'parent':
            student_obj = (
                User.objects.filter(role__iexact='student', username__iexact=username).first()
                or User.objects.filter(role__iexact='student', email__iexact=username).first()
                or User.objects.filter(role__iexact='student', first_name__iexact=username).first()
            )
            if student_obj:
                user = authenticate(request, username=student_obj.username, password=password)
                if user is not None:
                    logout(request)
                    request.session['parent_student_id'] = user.id
                    messages.success(request, f'Welcome Parent of {user.get_full_name() or user.username}!')
                    return redirect('parent_dashboard')

            parent_user = authenticate(request, username=username, password=password)
            if parent_user is not None and get_role(parent_user) == 'parent':
                login(request, parent_user)
                return redirect('parent_dashboard')

            messages.error(request, 'Invalid student/parent username or password!')
            return render(request, 'accounts/login.html', {'selected_role': 'parent'})

        # 2. Normal Login (Admin / Teacher / Student)
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect_by_role(user)
        else:
            messages.error(request, 'Invalid username or password!')
            return render(request, 'accounts/login.html', {'selected_role': selected_role or 'student'})

    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    return render(request, 'accounts/login.html', {'selected_role': 'student'})


def logout_view(request):
    logout(request)
    request.session.pop('parent_student_id', None)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


# ==========================================
# ROLE-BASED DASHBOARDS & MULTI-ADMIN ACTIONS
# ==========================================

@login_required
def admin_dashboard(request):
    if not request.user.is_superuser and get_role(request.user) not in ('superadmin', 'admin'):
        return redirect_by_role(request.user)

    my_inst = getattr(request.user, 'institution', None)

    admins_qs = scope_queryset(User.objects.filter(role__iexact='admin'), request.user).order_by('-id')
    teachers_qs = scope_queryset(User.objects.filter(role__iexact='teacher'), request.user).order_by('-id')
    students_qs = scope_queryset(User.objects.filter(role__iexact='student'), request.user).select_related('course').order_by('-id')
    courses_qs = scope_queryset(Course.objects.all(), request.user)
    subjects_qs = scope_queryset(Subject.objects.all(), request.user)
    exams_qs = scope_queryset(Exam.objects.all(), request.user)
    pending_qs = scope_queryset(FeePayment.objects.filter(status__iexact='pending'), request.user)

    pending_fees_count = pending_qs.count()
    pending_fees_amount = pending_qs.aggregate(total=Sum('amount'))['total'] or 0

    context = {
        'institution': my_inst,
        'admins': admins_qs,
        'teachers': teachers_qs,
        'students': students_qs,
        'total_admins': admins_qs.count(),
        'total_students': students_qs.count(),
        'total_teachers': teachers_qs.count(),
        'total_courses': courses_qs.count(),
        'total_subjects': subjects_qs.count(),
        'total_exams': exams_qs.count(),
        'pending_fees_count': pending_fees_count,
        'pending_fees_amount': pending_fees_amount,
    }
    return render(request, 'accounts/admin_dashboard.html', context)


@login_required
def add_member(request):
    """Admin -> Add Co-Admin, Teacher, ya Student (auto-linked to same School/College)."""
    if not request.user.is_superuser and get_role(request.user) not in ('superadmin', 'admin'):
        messages.error(request, 'Sirf Institution Admin hi naye members add kar sakta hai.')
        return redirect_by_role(request.user)

    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')
    institutions = Institution.objects.all().order_by('name') if request.user.is_superuser else None

    if request.method == 'POST':
        role = request.POST.get('role', '').strip().lower()
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '').strip()
        course_id = request.POST.get('course')

        target_inst = request.user.institution
        if request.user.is_superuser and not target_inst:
            inst_id = request.POST.get('institution')
            target_inst = Institution.objects.filter(id=inst_id).first() if inst_id else None

        if role not in ('admin', 'teacher', 'student'):
            messages.error(request, 'Invalid role selected.')
            return redirect('add_member')

        if not username or not password:
            messages.error(request, 'Username aur Password zaroori hain.')
            return redirect('add_member')

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, f'Username "{username}" pehle se exist karta hai.')
            return redirect('add_member')

        course = courses.filter(id=course_id).first() if (role == 'student' and course_id) else None

        user_kwargs = {
            'username': username,
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
            'password': password,
            'role': role,
            'institution': target_inst,
        }
        if has_field(User, 'phone') and phone:
            user_kwargs['phone'] = phone
        if role == 'student' and course:
            if has_field(User, 'course'):
                user_kwargs['course'] = course
            if has_field(User, 'student_class'):
                user_kwargs['student_class'] = course.name

        User.objects.create_user(**user_kwargs)
        messages.success(request, f'New {role.title()} ({username}) successfully added!')
        return redirect('admin_dashboard')

    return render(request, 'accounts/add_member.html', {
        'courses': courses,
        'institutions': institutions,
    })


@login_required
def edit_member(request, user_id):
    """Admin -> Apne School/College ke member (Admin/Teacher/Student) ki details edit karna."""
    if not request.user.is_superuser and get_role(request.user) not in ('superadmin', 'admin'):
        messages.error(request, 'Access denied.')
        return redirect_by_role(request.user)

    member = get_object_or_404(scope_queryset(User.objects.all(), request.user), id=user_id)
    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')

    if request.method == 'POST':
        member.first_name = request.POST.get('first_name', '').strip()
        member.last_name = request.POST.get('last_name', '').strip()
        member.email = request.POST.get('email', '').strip()

        if has_field(User, 'phone'):
            member.phone = request.POST.get('phone', '').strip()

        new_role = request.POST.get('role', '').strip().lower()
        if new_role in ('admin', 'teacher', 'student') and member.id != request.user.id:
            member.role = new_role

        if member.role == 'student':
            course_id = request.POST.get('course')
            course = courses.filter(id=course_id).first() if course_id else None
            if has_field(User, 'course'):
                member.course = course
            if has_field(User, 'student_class'):
                member.student_class = course.name if course else None

        new_password = request.POST.get('password', '').strip()
        if new_password:
            member.set_password(new_password)

        member.save()
        messages.success(request, f'{member.username} updated successfully!')
        return redirect('admin_dashboard')

    return render(request, 'accounts/edit_member.html', {
        'member': member,
        'courses': courses,
    })


@login_required
def delete_member(request, user_id):
    """Admin -> Apne School/College ke member ko delete karna (khud ko delete nahi kar sakta)."""
    if not request.user.is_superuser and get_role(request.user) not in ('superadmin', 'admin'):
        messages.error(request, 'Access denied.')
        return redirect_by_role(request.user)

    member = get_object_or_404(scope_queryset(User.objects.all(), request.user), id=user_id)

    if member.id == request.user.id:
        messages.error(request, 'Aap apna khud ka account delete nahi kar sakte.')
        return redirect('admin_dashboard')

    if request.method == 'POST':
        uname = member.username
        member.delete()
        messages.success(request, f'User "{uname}" successfully deleted.')
    return redirect('admin_dashboard')


@login_required
def teacher_dashboard(request):
    user = request.user
    role = get_role(user)
    if not (user.is_superuser or role in ['superadmin', 'admin', 'teacher']):
        return redirect_by_role(user)

    today = timezone.localdate()

    subjects = scope_queryset(Subject.objects.filter(teacher=user), user).select_related('course').order_by('name')
    courses = scope_queryset(Course.objects.all(), user).order_by('name')

    selected_course_id = request.GET.get('course', '').strip()
    selected_course = None

    today_attendance = (
        scope_queryset(Attendance.objects.filter(date=today), user)
        .select_related('student', 'subject', 'subject__course')
        .order_by('-id')
    )

    if selected_course_id:
        selected_course = courses.filter(id=selected_course_id).first()
        if selected_course:
            today_attendance = today_attendance.filter(subject__course=selected_course)

    present_today = today_attendance.filter(status__iexact='present').count()
    absent_today = today_attendance.filter(status__iexact='absent').count()

    grouped_attendance = defaultdict(list)
    for rec in today_attendance:
        class_name = rec.subject.course.name if rec.subject and rec.subject.course else 'General'
        grouped_attendance[class_name].append(rec)

    context = {
        'today': today,
        'subjects': subjects,
        'courses': courses,
        'selected_course': selected_course,
        'selected_course_id': selected_course_id,
        'total_subjects': subjects.count(),
        'total_students': scope_queryset(User.objects.filter(role__iexact='student'), user).count(),
        'present_today': present_today,
        'absent_today': absent_today,
        'grouped_attendance': dict(grouped_attendance),
    }
    return render(request, 'accounts/teacher_dashboard.html', context)


@login_required
def student_dashboard(request):
    user = request.user

    # 1. Attendance Summary + Chart Data
    attendance_qs = Attendance.objects.filter(student=user).select_related('subject', 'subject__course')
    total_classes = attendance_qs.count()
    present_count = attendance_qs.filter(status='present').count()
    absent_count = attendance_qs.filter(status='absent').count()
    late_count = attendance_qs.filter(status='late').count()
    attendance_pct = round((present_count / total_classes) * 100, 1) if total_classes > 0 else 0

    sub_att = defaultdict(lambda: {'present': 0, 'absent': 0})
    for row in attendance_qs:
        s_name = row.subject.name if row.subject else 'Unknown'
        if row.status == 'present':
            sub_att[s_name]['present'] += 1
        elif row.status == 'absent':
            sub_att[s_name]['absent'] += 1

    att_labels = list(sub_att.keys())
    att_present = [sub_att[k]['present'] for k in att_labels]
    att_absent = [sub_att[k]['absent'] for k in att_labels]

    # 2. Exam Marks & Average %
    marks_qs = Marks.objects.filter(student=user).select_related('exam', 'subject').order_by('-exam__date', 'subject__name')
    total_obtained = sum(float(m.marks_obtained) for m in marks_qs)
    total_max = sum(float(m.exam.total_marks) for m in marks_qs)
    avg_marks_pct = round((total_obtained / total_max) * 100, 1) if total_max > 0 else 0

    # 3. Subjects
    subjects = Subject.objects.filter(course=user.course).select_related('teacher') if getattr(user, 'course', None) else Subject.objects.none()

    # 4. Fees Status
    fees_qs = FeePayment.objects.filter(student=user).order_by('-id')
    total_paid = sum(float(f.amount) for f in fees_qs if getattr(f, 'status', '').lower() == 'paid')
    pending_fees_count = fees_qs.filter(status__iexact='pending').count()

    # 5. Recent Attendance
    recent_attendance = attendance_qs.order_by('-date', '-lecture')[:8]

    context = {
        'total_classes': total_classes,
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'attendance_pct': attendance_pct,
        'avg_marks_pct': avg_marks_pct,
        'marks_list': marks_qs,
        'subjects': subjects,
        'fees_list': fees_qs[:5],
        'total_paid': total_paid,
        'pending_fees_count': pending_fees_count,
        'recent_attendance': recent_attendance,
        'att_labels_json': json.dumps(att_labels),
        'att_present_json': json.dumps(att_present),
        'att_absent_json': json.dumps(att_absent),
    }
    return render(request, 'accounts/student_dashboard.html', context)


@login_required
def student_profile(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password successfully changed!')
            return redirect('student_profile')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/student_profile.html', {'form': form})


# ==========================================
# PARENT PORTAL (OPTION 1: STUDENT LOGIN)
# ==========================================

def parent_login(request):
    """Parent login using student's username / name / email and password."""
    if request.method == 'POST':
        identifier = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        student_obj = (
            User.objects.filter(role__iexact='student', username__iexact=identifier).first()
            or User.objects.filter(role__iexact='student', email__iexact=identifier).first()
            or User.objects.filter(role__iexact='student', first_name__iexact=identifier).first()
        )

        if student_obj:
            user = authenticate(request, username=student_obj.username, password=password)
            if user is not None:
                logout(request)
                request.session['parent_student_id'] = user.id
                messages.success(request, f'Welcome Parent of {user.get_full_name() or user.username}!')
                return redirect('parent_dashboard')

        messages.error(request, 'Student name/username ya password galat hai.')

    return render(request, 'accounts/parent_login.html')


def parent_logout(request):
    request.session.pop('parent_student_id', None)
    messages.info(request, 'Parent Portal se logout ho gaye.')
    return redirect('login')


def parent_dashboard(request):
    child_id = request.session.get('parent_student_id')
    child = None

    if child_id:
        child = get_object_or_404(User, id=child_id, role__iexact='student')
    elif request.user.is_authenticated and get_role(request.user) == 'parent':
        child = request.user.children.first() if hasattr(request.user, 'children') else getattr(request.user, 'child', None)
    else:
        return redirect('parent_login')

    if not child:
        return render(request, 'accounts/parent_dashboard.html', {'child': None})

    attendance_qs = Attendance.objects.filter(student=child).select_related('subject')
    total_classes = attendance_qs.count()
    present_count = attendance_qs.filter(status='present').count()
    absent_count = attendance_qs.filter(status='absent').count()
    late_count = attendance_qs.filter(status='late').count()
    attendance_pct = round((present_count / total_classes) * 100, 1) if total_classes > 0 else 0
    recent_attendance = attendance_qs.order_by('-date', '-lecture')[:15]

    marks_qs = Marks.objects.filter(student=child).select_related('exam', 'subject').order_by('-exam__date', 'subject__name')
    total_obtained = sum(float(m.marks_obtained) for m in marks_qs)
    total_max = sum(float(m.exam.total_marks) for m in marks_qs)
    avg_marks_pct = round((total_obtained / total_max) * 100, 1) if total_max > 0 else 0

    fees_qs = FeePayment.objects.filter(student=child).order_by('-date', '-id')
    total_paid = sum(float(f.amount) for f in fees_qs if f.status.lower() == 'paid')
    total_pending = sum(float(f.amount) for f in fees_qs if f.status.lower() != 'paid')
    pending_fees_count = fees_qs.exclude(status__iexact='paid').count()

    return render(request, 'accounts/parent_dashboard.html', {
        'child': child,
        'total_classes': total_classes,
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'attendance_pct': attendance_pct,
        'avg_marks_pct': avg_marks_pct,
        'marks_list': marks_qs,
        'fees_list': fees_qs,
        'total_paid': total_paid,
        'total_pending': total_pending,
        'pending_fees_count': pending_fees_count,
        'recent_attendance': recent_attendance,
    })


# ==========================================
# TEACHER DIRECT ACTIONS (ADD & IMPORT)
# ==========================================

@login_required
def teacher_add_student(request):
    if get_role(request.user) not in ['superadmin', 'admin', 'teacher'] and not request.user.is_superuser:
        return redirect_by_role(request.user)

    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')

    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        course_id = request.POST.get('course')
        password = request.POST.get('password', '').strip() or 'student123'

        if not username or not first_name:
            messages.error(request, 'First Name aur Username zaroori hain.')
        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, f'Username "{username}" pehle se exist karta hai.')
        else:
            course = courses.filter(id=course_id).first() if course_id else None
            User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=password,
                role='student',
                phone=phone,
                course=course,
                student_class=course.name if course else None,
                institution=getattr(request.user, 'institution', None),
            )
            messages.success(request, f'Student "{first_name} {last_name}" successfully add ho gaya!')
            return redirect('teacher_add_student')

    students = (
        scope_queryset(User.objects.filter(role__iexact='student'), request.user)
        .select_related('course')
        .order_by('-id')[:10]
    )
    context = {
        'courses': courses,
        'students': students,
    }
    return render(request, 'accounts/teacher_add_student.html', context)


@login_required
def teacher_import_students(request):
    if get_role(request.user) not in ['superadmin', 'admin', 'teacher'] and not request.user.is_superuser:
        return redirect_by_role(request.user)

    if request.method == 'POST' and request.FILES.get('student_file'):
        uploaded_file = request.FILES['student_file']
        file_name = uploaded_file.name.lower()
        rows = []

        try:
            if file_name.endswith('.xlsx'):
                wb = openpyxl.load_workbook(uploaded_file)
                sheet = wb.active
                for row in sheet.iter_rows(min_row=2, values_only=True):
                    if row and row[0]:
                        rows.append(row)
            elif file_name.endswith('.csv'):
                decoded_file = uploaded_file.read().decode('utf-8-sig')
                reader = csv.reader(io.StringIO(decoded_file))
                next(reader, None)
                for row in reader:
                    if row and row[0]:
                        rows.append(row)
            else:
                messages.error(request, 'Please upload only .xlsx or .csv file!')
                return redirect('teacher_import_students')

            added_count = 0
            skipped_count = 0
            user_inst = getattr(request.user, 'institution', None)

            for row in rows:
                username = str(row[0]).strip()
                first_name = str(row[1]).strip() if len(row) > 1 and row[1] else ''
                last_name = str(row[2]).strip() if len(row) > 2 and row[2] else ''
                email = str(row[3]).strip() if len(row) > 3 and row[3] else f'{username}@ems.com'
                phone = str(row[4]).strip() if len(row) > 4 and row[4] else ''
                password = str(row[5]).strip() if len(row) > 5 and row[5] else 'student123'

                if User.objects.filter(username__iexact=username).exists():
                    skipped_count += 1
                    continue

                User.objects.create_user(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    phone=phone,
                    password=password,
                    role='student',
                    institution=user_inst,
                )
                added_count += 1

            messages.success(
                request,
                f'{added_count} students imported successfully! ({skipped_count} skipped as duplicate.)'
            )
            return redirect('teacher_dashboard')

        except Exception as e:
            messages.error(request, f'Error reading file: {e}')

    return render(request, 'accounts/teacher_import_students.html')


@login_required
def teacher_mark_attendance(request):
    if get_role(request.user) not in ['superadmin', 'admin', 'teacher'] and not request.user.is_superuser:
        return redirect_by_role(request.user)

    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')
    selected_course_id = request.GET.get('course') or request.POST.get('course')
    selected_subject_id = request.GET.get('subject') or request.POST.get('subject')
    selected_lecture = int(request.GET.get('lecture') or request.POST.get('lecture') or 1)
    date_str = request.GET.get('date') or request.POST.get('date')

    try:
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else date.today()
    except ValueError:
        selected_date = date.today()

    selected_course = courses.filter(id=selected_course_id).first() if selected_course_id else courses.first()

    subjects = (
        scope_queryset(Subject.objects.select_related('teacher').filter(course=selected_course), request.user).order_by('name')
        if selected_course else Subject.objects.none()
    )
    selected_subject = subjects.filter(id=selected_subject_id).first() if selected_subject_id else None
    if not selected_subject:
        selected_subject = subjects.first()

    students = (
        scope_queryset(User.objects.filter(role__iexact='student', course=selected_course), request.user).order_by('first_name', 'username')
        if selected_course else User.objects.none()
    )

    if request.method == 'POST' and selected_subject:
        att_defaults_extra = {}
        if has_field(Attendance, 'institution') and getattr(request.user, 'institution', None):
            att_defaults_extra['institution'] = request.user.institution

        for st in students:
            status = 'present' if request.POST.get(f'status_{st.id}') == 'on' else 'absent'
            Attendance.objects.update_or_create(
                student=st,
                subject=selected_subject,
                date=selected_date,
                lecture=selected_lecture,
                defaults={'status': status, **att_defaults_extra},
            )
        messages.success(
            request,
            f'Attendance saved: {selected_course.name} | {selected_subject.name} | Lecture {selected_lecture} ({selected_date.strftime("%d %b %Y")})'
        )
        return redirect(
            f"{request.path}?course={selected_course.id}&subject={selected_subject.id}&lecture={selected_lecture}&date={selected_date}"
        )

    existing = {}
    if selected_subject:
        existing = {
            r.student_id: r.status
            for r in Attendance.objects.filter(
                subject=selected_subject,
                date=selected_date,
                lecture=selected_lecture,
            )
        }

    student_list = []
    present_count = 0
    absent_count = 0
    for st in students:
        is_present = existing.get(st.id, 'present') == 'present'
        if is_present:
            present_count += 1
        else:
            absent_count += 1
        student_list.append({'user': st, 'is_present': is_present})

    context = {
        'courses': courses,
        'subjects': subjects,
        'selected_course': selected_course,
        'selected_subject': selected_subject,
        'selected_lecture': selected_lecture,
        'lectures': [1, 2, 3, 4],
        'selected_date': selected_date,
        'student_list': student_list,
        'present_count': present_count,
        'absent_count': absent_count,
    }
    return render(request, 'accounts/teacher_mark_attendance.html', context)


@login_required
def teacher_add_marks(request):
    if get_role(request.user) not in ['superadmin', 'admin', 'teacher'] and not request.user.is_superuser:
        return redirect_by_role(request.user)

    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')
    selected_course_id = request.GET.get('course') or request.POST.get('course')
    selected_course = courses.filter(id=selected_course_id).first() if selected_course_id else courses.first()

    subjects = (
        scope_queryset(Subject.objects.filter(course=selected_course), request.user).order_by('name')
        if selected_course else Subject.objects.none()
    )
    selected_subject_id = request.GET.get('subject') or request.POST.get('subject')
    selected_subject = subjects.filter(id=selected_subject_id).first() if selected_subject_id else subjects.first()

    students = (
        scope_queryset(User.objects.filter(role__iexact='student', course=selected_course), request.user).order_by('first_name', 'username')
        if selected_course else User.objects.none()
    )

    exam_name = (request.GET.get('exam_name') or request.POST.get('exam_name') or '').strip()
    total_marks_raw = (request.GET.get('total_marks') or request.POST.get('total_marks') or '100').strip()
    exam_date_str = (request.GET.get('exam_date') or request.POST.get('exam_date') or str(date.today())).strip()

    try:
        total_marks = int(total_marks_raw) if int(total_marks_raw) > 0 else 100
    except ValueError:
        total_marks = 100

    try:
        exam_date = datetime.strptime(exam_date_str, '%Y-%m-%d').date()
    except ValueError:
        exam_date = date.today()

    if request.method == 'POST' and selected_course and selected_subject:
        if not exam_name:
            messages.error(request, 'Kripya Exam / Test Name enter karein.')
        else:
            user_inst = getattr(request.user, 'institution', None)
            exam_defaults = {
                'date': exam_date,
                'total_marks': total_marks,
            }
            if has_field(Exam, 'institution') and user_inst:
                exam_defaults['institution'] = user_inst

            exam_obj, _ = Exam.objects.update_or_create(
                name=exam_name,
                course=selected_course,
                defaults=exam_defaults,
            )

            marks_extra = {'institution': user_inst} if (has_field(Marks, 'institution') and user_inst) else {}
            saved_count = 0
            for st in students:
                raw_val = request.POST.get(f'marks_{st.id}', '').strip()
                if raw_val == '':
                    continue
                try:
                    val = float(raw_val)
                except ValueError:
                    continue

                val = max(0, min(val, float(total_marks)))
                Marks.objects.update_or_create(
                    exam=exam_obj,
                    subject=selected_subject,
                    student=st,
                    defaults={'marks_obtained': val, **marks_extra},
                )
                saved_count += 1

            messages.success(
                request,
                f'{saved_count} students ke marks saved: {selected_course.name} | {selected_subject.name} | {exam_name} (Out of {total_marks})'
            )
            return redirect(
                f"{request.path}?course={selected_course.id}&subject={selected_subject.id}&exam_name={exam_name}&total_marks={total_marks}&exam_date={exam_date}"
            )

    existing = {}
    if selected_course and selected_subject and exam_name:
        exam_obj = scope_queryset(Exam.objects.filter(name__iexact=exam_name, course=selected_course), request.user).first()
        if exam_obj:
            total_marks = exam_obj.total_marks
            exam_date = exam_obj.date
            existing = {
                m.student_id: m.marks_obtained
                for m in Marks.objects.filter(exam=exam_obj, subject=selected_subject)
            }

    student_rows = [
        {'user': st, 'marks': existing.get(st.id, '')}
        for st in students
    ]

    recent_exams = (
        scope_queryset(Exam.objects.filter(course=selected_course), request.user).order_by('-date', '-id')[:6]
        if selected_course else Exam.objects.none()
    )

    context = {
        'courses': courses,
        'selected_course': selected_course,
        'subjects': subjects,
        'selected_subject': selected_subject,
        'exam_name': exam_name,
        'total_marks': total_marks,
        'exam_date': exam_date,
        'student_rows': student_rows,
        'recent_exams': recent_exams,
    }
    return render(request, 'accounts/teacher_add_marks.html', context)