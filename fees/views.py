import csv
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from academics.models import Course
from .forms import FeePaymentForm
from .models import FeePayment
from django.core.mail import send_mail
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

@login_required
def fees_list(request):
    user = request.user
    is_staff_role = getattr(user, 'role', '') in ('admin', 'teacher') or user.is_superuser

    if is_staff_role:
        fees_qs = FeePayment.objects.select_related('student', 'course').all()
    else:
        fees_qs = FeePayment.objects.select_related('student', 'course').filter(student=user)

    courses = Course.objects.all().order_by('name')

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
        if form.is_valid():
            fee = form.save(commit=False)
            if not fee.course and getattr(fee.student, 'course', None):
                fee.course = fee.student.course
            fee.save()
            messages.success(request, f'Fee record added for {fee.student.username}.')
            return redirect('fees_list')
        else:
            messages.error(request, 'Please fix the errors in the form.')
    else:
        form = FeePaymentForm()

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
    if getattr(request.user, 'role', '') not in ('admin', 'teacher') and not request.user.is_superuser:
        return redirect('fees_list')

    fee = get_object_or_404(FeePayment, id=fee_id)
    fee.status = 'paid' if fee.status != 'paid' else 'pending'
    fee.save()
    messages.success(request, f'{fee.student.username} status updated to {fee.status.capitalize()}.')
    return redirect('fees_list')

@login_required
def send_fee_reminder_emails(request):
    if request.method != 'POST':
        return redirect(request.META.get('HTTP_REFERER') or 'teacher_dashboard')

    user = request.user
    role = (getattr(user, 'role', '') or '').strip().lower()
    if not (user.is_superuser or role in ['admin', 'teacher']):
        messages.error(request, 'You do not have permission to send fee emails.')
        return redirect('teacher_dashboard')

    # Always use authenticated sender email from settings.py
    sender_email = (settings.DEFAULT_FROM_EMAIL or '').strip()
    if not sender_email:
        messages.error(request, 'DEFAULT_FROM_EMAIL is empty in settings.py.')
        return redirect(request.META.get('HTTP_REFERER') or 'teacher_dashboard')

    pending_fees = (
        FeePayment.objects
        .filter(status__iexact='pending')
        .select_related('student')
    )

    course_filter = (request.POST.get('course') or '').strip()
    if course_filter:
        pending_fees = pending_fees.filter(student__course_id=course_filter)

    if not pending_fees.exists():
        messages.info(request, 'No pending fee records found.')
        return redirect(request.META.get('HTTP_REFERER') or 'teacher_dashboard')

    emails_to_send = []
    skipped_count = 0

    for fee in pending_fees:
        student = fee.student
        student_email = (getattr(student, 'email', '') or '').strip()

        # Skip if no student or email is empty
        if not student or not student_email:
            skipped_count += 1
            continue

        # Validate email format; skip if invalid
        try:
            validate_email(student_email)
        except ValidationError:
            skipped_count += 1
            continue

        student_name = student.get_full_name() or student.username
        subject = f'Fee Payment Reminder: ₹{fee.amount} Pending | EMS Portal'
        text_body = (
            f'Dear {student_name},\n\n'
            f'This is a reminder that your fee payment is currently pending.\n\n'
            f'Amount Due: ₹{fee.amount}\n'
            f'Date      : {fee.date}\n'
            f'Status    : PENDING\n\n'
            f'Please clear the pending amount at your earliest convenience.\n\n'
            f'Best regards,\n'
            f'{user.get_full_name() or user.username}\n'
            f'EMS Portal'
        )

        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=sender_email,
            to=[student_email],
        )
        emails_to_send.append(msg)

    if not emails_to_send:
        messages.warning(
            request,
            f'No emails sent. Valid email addresses missing ({skipped_count} invalid/empty skipped).'
        )
        return redirect(request.META.get('HTTP_REFERER') or 'teacher_dashboard')

    try:
        connection = get_connection(fail_silently=False)
        sent_count = connection.send_messages(emails_to_send)
        connection.close()

        messages.success(
            request,
            f'{sent_count} valid email(s) sent successfully ({skipped_count} invalid/empty skipped).'
        )
    except Exception as e:
        messages.error(request, f'Email sending failed: {e}')

    return redirect(request.META.get('HTTP_REFERER') or 'teacher_dashboard')