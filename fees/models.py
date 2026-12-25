from django.conf import settings
from django.db import models
from django.utils import timezone
from academics.models import Course


class FeePayment(models.Model):
    STATUS_CHOICES = [
        ('paid', 'Paid'),
        ('pending', 'Pending'),
        ('partial', 'Partial'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('upi', 'UPI / Online'),
        ('card', 'Card'),
        ('bank', 'Bank Transfer'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'student'},
        related_name='fee_payments',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fee_payments',
    )
    fee_title = models.CharField(max_length=100, default='Tuition Fee')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default='upi',
    )
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    date = models.DateField(default=timezone.now)
    remarks = models.TextField(blank=True, null=True)
    institution = models.ForeignKey('accounts.Institution', on_delete=models.CASCADE, null=True, blank=True)
    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f"{self.student.username} - {self.fee_title} - ₹{self.amount} ({self.status})"