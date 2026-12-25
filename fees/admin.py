from django.contrib import admin
from .models import FeePayment


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'fee_title', 'amount', 'status', 'payment_method', 'date', 'institution')
    list_filter = ('institution', 'status', 'payment_method', 'course', 'date')
    search_fields = ('student__username', 'student__first_name', 'fee_title', 'transaction_id')
    date_hierarchy = 'date'
    ordering = ('-date', '-id')