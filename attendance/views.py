import csv
import json
from collections import defaultdict
from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render

from academics.models import Course, Subject
from accounts.views import get_role, scope_queryset
from .models import Attendance


@login_required
def attendance_list(request):
    # Role + Institution ke hisaab se records
    if get_role(request.user) == 'student':
        base_records = Attendance.objects.filter(student=request.user).select_related(
            'student', 'subject', 'subject__course'
        )
    else:
        base_records = scope_queryset(Attendance.objects.all(), request.user).select_related(
            'student', 'subject', 'subject__course'
        )

    courses = scope_queryset(Course.objects.all(), request.user).order_by('name')
    subjects = (
        scope_queryset(Subject.objects.all(), request.user)
        .select_related('course')
        .order_by('name')
    )

    # URL se filter values lo
    search_query = request.GET.get('q', '').strip()
    selected_course = request.GET.get('course', '')
    selected_subject = request.GET.get('subject', '')
    selected_lecture = request.GET.get('lecture', '')
    status_filter = request.GET.get('status', '')
    date_filter = request.GET.get('date', '')
    range_filter = request.GET.get('range', '1m')  # '1d', '1m', '6m', 'all'

    records = base_records
    today = date.today()

    # 1 Day / 1 Month / 6 Month filter (agar exact date nahi di hai)
    if date_filter:
        records = records.filter(date=date_filter)
        range_label = f"Date: {date_filter}"
    elif range_filter == '1d':
        records = records.filter(date=today)
        range_label = "Last 1 Day (Today)"
    elif range_filter == '1m':
        start_date = today - timedelta(days=30)
        records = records.filter(date__gte=start_date, date__lte=today)
        range_label = "Last 1 Month (30 Days)"
    elif range_filter == '6m':
        start_date = today - timedelta(days=180)
        records = records.filter(date__gte=start_date, date__lte=today)
        range_label = "Last 6 Months (180 Days)"
    else:
        range_label = "All Time"

    if search_query:
        records = records.filter(
            Q(student__username__icontains=search_query) |
            Q(student__first_name__icontains=search_query) |
            Q(subject__name__icontains=search_query)
        )

    if selected_course:
        records = records.filter(subject__course_id=selected_course)

    if selected_subject:
        records = records.filter(subject_id=selected_subject)

    if selected_lecture in ('1', '2', '3', '4'):
        records = records.filter(lecture=int(selected_lecture))

    if status_filter in ('present', 'absent', 'late'):
        records = records.filter(status=status_filter)

    # CSV Export (Selected class + active filters ke hisaab se)
    if request.GET.get('export') == 'csv':
        export_records = records.order_by('-date', 'lecture', 'student__username')

        if selected_course:
            c_obj = courses.filter(id=selected_course).first()
            class_slug = c_obj.name.replace(' ', '_') if c_obj else 'class'
        else:
            class_slug = 'all_classes'

        filename = f"attendance_{class_slug}_{today.strftime('%d-%m-%Y')}.csv"
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        writer.writerow(['Date', 'Class', 'Student Name', 'Username', 'Subject', 'Lecture', 'Status'])

        for rec in export_records:
            writer.writerow([
                f"'{rec.date.strftime('%d-%m-%Y')}" if rec.date else '',
                rec.subject.course.name if rec.subject and rec.subject.course else '',
                rec.student.get_full_name() or rec.student.username,
                rec.student.username,
                rec.subject.name if rec.subject else '',
                f'Lecture {rec.lecture}',
                rec.status.capitalize(),
            ])

        return response

    # Summary counts (filtered records par)
    total_records = records.count()
    present_count = records.filter(status='present').count()
    absent_count = records.filter(status='absent').count()
    late_count = records.filter(status='late').count()
    overall_pct = round((present_count / total_records) * 100, 1) if total_records > 0 else 0

    # 1. Class-wise Grouping + Class Chart Data
    class_groups = []
    class_labels = []
    class_present = []
    class_absent = []

    for course in courses:
        if selected_course and str(course.id) != str(selected_course):
            continue
        course_records = records.filter(subject__course=course).order_by('-date', '-lecture')
        if course_records.exists():
            p_cnt = course_records.filter(status='present').count()
            a_cnt = course_records.filter(status='absent').count()
            l_cnt = course_records.filter(status='late').count()

            class_groups.append({
                'course': course,
                'records': course_records,
                'present': p_cnt,
                'absent': a_cnt,
                'late': l_cnt,
            })

            class_labels.append(course.name)
            class_present.append(p_cnt)
            class_absent.append(a_cnt)

    # 2. Subject-wise Chart Data
    subject_stats = defaultdict(lambda: {'present': 0, 'absent': 0})
    for row in records:
        s_name = row.subject.name if row.subject else 'Unknown'
        if row.status == 'present':
            subject_stats[s_name]['present'] += 1
        elif row.status == 'absent':
            subject_stats[s_name]['absent'] += 1

    subject_labels = list(subject_stats.keys())
    subject_present = [subject_stats[k]['present'] for k in subject_labels]
    subject_absent = [subject_stats[k]['absent'] for k in subject_labels]

    # 3. Lecture-wise (1-4) Chart Data
    lecture_labels = ['Lecture 1', 'Lecture 2', 'Lecture 3', 'Lecture 4']
    lecture_present = []
    lecture_absent = []
    for lec in (1, 2, 3, 4):
        lecture_present.append(records.filter(lecture=lec, status='present').count())
        lecture_absent.append(records.filter(lecture=lec, status='absent').count())

    return render(request, 'attendance/attendance_list.html', {
        'courses': courses,
        'subjects': subjects,
        'class_groups': class_groups,
        'total_records': total_records,
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'overall_pct': overall_pct,
        'range_filter': range_filter,
        'range_label': range_label,
        'search_query': search_query,
        'selected_course': selected_course,
        'selected_subject': selected_subject,
        'selected_lecture': selected_lecture,
        'status_filter': status_filter,
        'date_filter': date_filter,
        # JSON for Chart.js
        'class_labels_json': json.dumps(class_labels),
        'class_present_json': json.dumps(class_present),
        'class_absent_json': json.dumps(class_absent),
        'subject_labels_json': json.dumps(subject_labels),
        'subject_present_json': json.dumps(subject_present),
        'subject_absent_json': json.dumps(subject_absent),
        'lecture_labels_json': json.dumps(lecture_labels),
        'lecture_present_json': json.dumps(lecture_present),
        'lecture_absent_json': json.dumps(lecture_absent),
    })