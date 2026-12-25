import csv

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.validators import validate_email
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from academics.models import Course
from accounts.models import User
from accounts.views import get_role, scope_queryset
from .forms import FeePaymentForm
from .models import FeePayment


@login_required
def fees_list(request):
    user = request.user
    is_staff_role = get_role(user) in ('admin', 'teacher') or user.is_superuser

    if is_staff_role:
        fees_qs = scope_queryset(FeePayment.objects.all(), user).select_related('student', 'course')
    else:
        fees_qs = FeePayment.objects.select_related('student', 'course').filter(student=user)

    courses = scope_queryset(Course.objects.all(), user).order_by('name')
    inst_students = scope_queryset(User.objects.filter(role__iexact='student'), user).order_by('first_name', 'username')

    # Search, Class & Status Filter
    search_query = request.GET.get('q', '').strip()
    course_filter = request.GET.get('course', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if search_query:
        fees_qs = fees_qs.filter(
            Q(student__username__icontains=search_query) |
            Q(student__first_name__icontains=search_query) |
            Q(student__last_name__icontains=search_query) |
            Q(course__name__icontains=search_query) |
            Q(fee_title__icontains=search_query) |
            Q(transaction_id__icontains=search_query)
        )

    if course_filter.isdigit():
        fees_qs = fees_qs.filter(course_id=int(course_filter))

    if status_filter in ('paid', 'pending', 'partial'):
        fees_qs = fees_qs.filter(status=status_filter)

    # CSV Export
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        response['Content-Disposition'] = 'attachment; filename="fees_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Date', 'Student', 'Class', 'Fee Title', 'Amount', 'Status', 'Method', 'Transaction ID'])
        for f in fees_qs:
            writer.writerow([
                f.date.strftime('%d-%m-%Y') if f.date else '',
                f.student.get_full_name() or f.student.username,
                f.course.name if f.course else '',
                f.fee_title,
                f.amount,
                f.status.capitalize(),
                f.get_payment_method_display(),
                f.transaction_id or '',
            ])
        return response

    # Add New Fee Payment (Admin / Teacher only)
    if request.method == 'POST' and is_staff_role:
        form = FeePaymentForm(request.POST)
        if 'student' in form.fields:
            form.fields['student'].queryset = inst_students
        if 'course' in form.fields:
            form.fields['course'].queryset = courses

        if form.is_valid():
            fee = form.save(commit=False)
            if not fee.course and getattr(fee.student, 'course', None):
                fee.course = fee.student.course
            fee.institution = getattr(user, 'institution', None)
            fee.save()
            messages.success(request, f'Fee record added for {fee.student.username}.')
            return redirect('fees_list')
        else:
            messages.error(request, 'Please fix the errors in the form.')
    else:
        form = FeePaymentForm()
        if 'student' in form.fields:
            form.fields['student'].queryset = inst_students
        if 'course' in form.fields:
            form.fields['course'].queryset = courses

    # Summary KPIs
    total_paid = fees_qs.filter(status='paid').aggregate(total=Sum('amount'))['total'] or 0
    total_pending = fees_qs.filter(status='pending').aggregate(total=Sum('amount'))['total'] or 0
    total_records = fees_qs.count()

    return render(request, 'fees/fees_list.html', {
        'fees': fees_qs,
        'courses': courses,
        'form': form,
        'is_staff_role': is_staff_role,
        'total_paid': total_paid,
        'total_pending': total_pending,
        'total_records': total_records,
        'search_query': search_query,
        'course_filter': course_filter,
        'status_filter': status_filter,
    })


@login_required
def toggle_fee_status(request, fee_id):
    if get_role(request.user) not in ('admin', 'teacher') and not request.user.is_superuser:
        return redirect('fees_list')

    fee = get_object_or_404(scope_queryset(FeePayment.objects.all(), request.user), id=fee_id)
    fee.status = 'paid' if fee.status != 'paid' else 'pending'
    fee.save()
    messages.success(request, f'{fee.student.username} status updated to {fee.status.capitalize()}.')
    return redirect('fees_list')

@login_required
def send_fee_reminder_emails(request):
    redirect_url = request.META.get('HTTP_REFERER') or 'teacher_dashboard'
    if request.method != 'POST':
        return redirect(redirect_url)

    user = request.user
    if not (user.is_superuser or get_role(user) in ['admin', 'superadmin', 'teacher']):
        return redirect('teacher_dashboard')

    sender_email = (settings.DEFAULT_FROM_EMAIL or '').strip()
    if not sender_email:
        return redirect(redirect_url)

    pending_fees = (
        scope_queryset(FeePayment.objects.filter(status__iexact='pending'), user)
        .select_related('student')
    )

    course_filter = (request.POST.get('course') or '').strip()
    if course_filter:
        pending_fees = pending_fees.filter(student__course_id=course_filter)

    inst_name = user.institution.name if getattr(user, 'institution', None) else 'PathshalaPulse'
    sender_name = user.get_full_name() or user.username
    emails_to_send = []

    for fee in pending_fees:
        student = fee.student
        student_email = (getattr(student, 'email', '') or '').strip()
        if not student or not student_email:
            continue

        try:
            validate_email(student_email)
        except ValidationError:
            continue

        student_name = student.get_full_name() or student.username
        subject = f'Fee Payment Reminder: ₹{fee.amount} Pending | {inst_name}'
        text_body = (
            f'Dear {student_name},\n\n'
            f'This is a reminder that your fee payment is currently pending.\n\n'
            f'Amount Due: ₹{fee.amount}\n'
            f'Date      : {fee.date}\n'
            f'Status    : PENDING\n\n'
            f'Please clear the pending amount at your earliest convenience.\n\n'
            f'Best regards,\n'
            f'{sender_name}\n'
            f'{inst_name}'
        )

        emails_to_send.append(
            EmailMultiAlternatives(
                subject=subject,
                body=text_body,
                from_email=sender_email,
                to=[student_email],
            )
        )

    if emails_to_send:
        try:
            connection = get_connection(fail_silently=True)
            connection.send_messages(emails_to_send)
            connection.close()
        except Exception:
            pass

    messages.success(request, 'Fee reminder emails sent successfully.')
    return redirect(redirect_url)