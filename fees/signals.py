from django.conf import settings
from django.core.mail import send_mail
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import FeePayment


@receiver(post_save, sender=FeePayment)
def send_fee_email(sender, instance, created, **kwargs):
    student = instance.student
    if not student or not student.email:
        return

    name = student.get_full_name() or student.username
    status = (instance.status or '').strip().lower()

    if status == 'paid':
        subject = f'Payment Confirmation: ₹{instance.amount} Received | PathshalaPulse'
        message = (
            f'Dear {name},\n\n'
            f'We are pleased to confirm that your fee payment has been successfully received. '
            f'Please find the payment details below:\n\n'
            f'Fee Title      : {instance.fee_title}\n'
            f'Amount Paid    : ₹{instance.amount}\n'
            f'Payment Date   : {instance.date}\n'
            f'Payment Method : {instance.get_payment_method_display()}\n'
            f'Status         : PAID\n\n'
            f'If you have any questions, please contact the administration office.\n\n'
            f'Best regards,\n'
            f'Accounts Department\n'
            f'PathshalaPulse'
        )
    else:
        subject = f'Fee Payment Reminder: ₹{instance.amount} Pending | PathshalaPulse'
        message = (
            f'Dear {name},\n\n'
            f'This is a gentle reminder that your fee payment is currently pending. '
            f'Please review the details below:\n\n'
            f'Fee Title   : {instance.fee_title}\n'
            f'Amount Due  : ₹{instance.amount}\n'
            f'Record Date : {instance.date}\n'
            f'Status      : PENDING\n\n'
            f'We kindly request you to clear the pending amount at your earliest convenience. '
            f'If you have already made the payment, please disregard this message.\n\n'
            f'Best regards,\n'
            f'Accounts Department\n'
            f'PathshalaPulse'
        )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[student.email],
            fail_silently=False,
        )
    except Exception as e:
        print(f'Email send failed: {e}')