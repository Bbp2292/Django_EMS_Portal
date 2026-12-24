from django.contrib import admin
from .models import FeePayment


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'fee_title', 'amount', 'status', 'payment_method', 'date')
    list_filter = ('status', 'payment_method', 'course', 'date')
    search_fields = ('student__username', 'student__first_name', 'transaction_id', 'fee_title')
    list_editable = ('status',)