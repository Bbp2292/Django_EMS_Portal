import csv
import json
from collections import defaultdict
from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import render

from academics.models import Course, Subject
from accounts.views import get_role, scope_queryset
from .models import Attendance


@login_required
def student_attendance(request):
    user = request.user
    records = (
        Attendance.objects.filter(student=user)
        .select_related('subject', 'subject__course')
        .order_by('-date')
    )

    # Optional filters (?range=week|month|all & ?status=present|absent)
    range_filter = (request.GET.get('range') or 'all').strip().lower()
    status_filter = (request.GET.get('status') or '').strip().lower()

    today = date.today()
    if range_filter == 'week':
        records = records.filter(date__gte=today - timedelta(days=7))
    elif range_filter == 'month':
        records = records.filter(date__gte=today - timedelta(days=30))

    if status_filter in ('present', 'absent'):
        records = records.filter(status__iexact=status_filter)

    # Analytics summary (on filtered records)
    stats = records.aggregate(
        total=Count('id'),
        present=Count('id', filter=Q(status__iexact='present')),
        absent=Count('id', filter=Q(status__iexact='absent')),
    )
    total = stats['total'] or 0
    present = stats['present'] or 0
    absent = stats['absent'] or 0
    percentage = round((present / total) * 100, 1) if total > 0 else 0

    context = {
        'records': records,
        'total_days': total,
        'present_days': present,
        'absent_days': absent,
        'attendance_pct': percentage,
        'range_filter': range_filter,
        'status_filter': status_filter,
    }
    return render(request, 'attendance/student_attendance.html', context)

@login_required
def attendance_list(request):
    user = request.user
    role = get_role(user)
    is_student = not (user.is_superuser or role in ('admin', 'superadmin', 'teacher'))

    # 1. Base queryset (strictly scoped by role / institution)
    if is_student:
        qs = (
            Attendance.objects.filter(student=user)
            .select_related('student', 'subject', 'subject__course')
            .order_by('-date', 'lecture', 'student__username')
        )
        courses = Course.objects.filter(id=user.course_id) if getattr(user, 'course_id', None) else Course.objects.none()
        subjects = Subject.objects.filter(course__in=courses).order_by('name')
    else:
        qs = (
            scope_queryset(Attendance.objects.all(), user)
            .select_related('student', 'subject', 'subject__course')
            .order_by('-date', 'lecture', 'student__username')
        )
        courses = scope_queryset(Course.objects.all(), user).order_by('name')
        subjects = scope_queryset(Subject.objects.all(), user).select_related('course').order_by('name')

    # 2. Read GET filter parameters
    range_filter = (request.GET.get('range') or 'all').strip().lower()
    selected_course = (request.GET.get('course') or '').strip()
    selected_subject = (request.GET.get('subject') or '').strip()
    selected_lecture = (request.GET.get('lecture') or '').strip()
    status_filter = (request.GET.get('status') or '').strip().lower()
    date_filter = (request.GET.get('date') or '').strip()
    search_query = (request.GET.get('q') or '').strip()

    # 3. Filter dropdown subjects if a class is selected
    if selected_course.isdigit():
        subjects = subjects.filter(course_id=int(selected_course))

    # 4. Apply exact date OR quick time range
    today = date.today()
    range_label = 'All Time'
    if date_filter:
        qs = qs.filter(date=date_filter)
        range_label = f'Date: {date_filter}'
    elif range_filter == '1d':
        qs = qs.filter(date=today)
        range_label = 'Today (1 Day)'
    elif range_filter == '1m':
        qs = qs.filter(date__gte=today - timedelta(days=30))
        range_label = 'Last 1 Month'
    elif range_filter == '6m':
        qs = qs.filter(date__gte=today - timedelta(days=180))
        range_label = 'Last 6 Months'
    else:
        range_filter = 'all'

    # 5. Apply remaining filters
    if selected_course.isdigit():
        qs = qs.filter(subject__course_id=int(selected_course))
    if selected_subject.isdigit():
        qs = qs.filter(subject_id=int(selected_subject))
    if selected_lecture.isdigit():
        qs = qs.filter(lecture=int(selected_lecture))
    if status_filter in ('present', 'absent', 'late'):
        qs = qs.filter(status__iexact=status_filter)
    if search_query:
        qs = qs.filter(
            Q(student__username__icontains=search_query)
            | Q(student__first_name__icontains=search_query)
            | Q(student__last_name__icontains=search_query)
            | Q(subject__name__icontains=search_query)
            | Q(subject__course__name__icontains=search_query)
        )

    # 6. CSV Export (?export=csv)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attendance_report_{today}.csv"'
        writer = csv.writer(response)
        writer.writerow(['Date', 'Student Username', 'Student Name', 'Class', 'Subject', 'Lecture', 'Status'])
        for rec in qs:
            writer.writerow([
                rec.date,
                rec.student.username,
                rec.student.get_full_name() or rec.student.username,
                rec.subject.course.name if rec.subject and rec.subject.course else '',
                rec.subject.name if rec.subject else '',
                rec.lecture,
                rec.status.title(),
            ])
        return response

    # 7. Overall KPI Stats
    stats = qs.aggregate(
        total=Count('id'),
        present=Count('id', filter=Q(status__iexact='present')),
        absent=Count('id', filter=Q(status__iexact='absent')),
        late=Count('id', filter=Q(status__iexact='late')),
    )
    total_records = stats['total'] or 0
    present_count = stats['present'] or 0
    absent_count = stats['absent'] or 0
    overall_pct = round((present_count / total_records) * 100, 1) if total_records > 0 else 0

    # 8. Group records by Class for the Class Tabs
    grouped_map = defaultdict(list)
    for rec in qs:
        course = rec.subject.course if rec.subject and rec.subject.course else None
        if course:
            grouped_map[course].append(rec)

    class_groups = []
    for course in sorted(grouped_map.keys(), key=lambda c: c.name):
        recs = grouped_map[course]
        c_present = sum(1 for r in recs if r.status.lower() == 'present')
        c_absent = sum(1 for r in recs if r.status.lower() == 'absent')
        c_late = sum(1 for r in recs if r.status.lower() == 'late')
        class_groups.append({
            'course': course,
            'records': recs,
            'present': c_present,
            'absent': c_absent,
            'late': c_late,
        })

    # 9. Chart 1: Class-wise data
    class_labels = [g['course'].name for g in class_groups]
    class_present = [g['present'] for g in class_groups]
    class_absent = [g['absent'] for g in class_groups]

    # 10. Chart 2: Subject-wise data
    sub_stats = defaultdict(lambda: {'present': 0, 'absent': 0})
    for rec in qs:
        sub_name = rec.subject.name if rec.subject else 'Unknown'
        st = rec.status.lower()
        if st == 'present':
            sub_stats[sub_name]['present'] += 1
        elif st == 'absent':
            sub_stats[sub_name]['absent'] += 1

    subject_labels = list(sub_stats.keys())
    subject_present = [sub_stats[k]['present'] for k in subject_labels]
    subject_absent = [sub_stats[k]['absent'] for k in subject_labels]

    # 11. Chart 3: Lecture-wise (1-4) data
    lec_stats = {i: {'present': 0, 'absent': 0} for i in range(1, 5)}
    for rec in qs:
        if rec.lecture in lec_stats:
            st = rec.status.lower()
            if st == 'present':
                lec_stats[rec.lecture]['present'] += 1
            elif st == 'absent':
                lec_stats[rec.lecture]['absent'] += 1

    lecture_labels = [f'Lec {i}' for i in range(1, 5)]
    lecture_present = [lec_stats[i]['present'] for i in range(1, 5)]
    lecture_absent = [lec_stats[i]['absent'] for i in range(1, 5)]

    context = {
        'range_filter': range_filter,
        'range_label': range_label,
        'courses': courses,
        'subjects': subjects,
        'selected_course': selected_course,
        'selected_subject': selected_subject,
        'selected_lecture': selected_lecture,
        'status_filter': status_filter,
        'date_filter': date_filter,
        'search_query': search_query,
        'total_records': total_records,
        'present_count': present_count,
        'absent_count': absent_count,
        'overall_pct': overall_pct,
        'class_groups': class_groups,
        'class_labels_json': json.dumps(class_labels),
        'class_present_json': json.dumps(class_present),
        'class_absent_json': json.dumps(class_absent),
        'subject_labels_json': json.dumps(subject_labels),
        'subject_present_json': json.dumps(subject_present),
        'subject_absent_json': json.dumps(subject_absent),
        'lecture_labels_json': json.dumps(lecture_labels),
        'lecture_present_json': json.dumps(lecture_present),
        'lecture_absent_json': json.dumps(lecture_absent),
    }
    return render(request, 'attendance/attendance_list.html', context)
