from django import forms
from django.contrib.auth import get_user_model
from .models import FeePayment

User = get_user_model()


class FeePaymentForm(forms.ModelForm):
    class Meta:
        model = FeePayment
        fields = ['student', 'course', 'fee_title', 'amount', 'status', 'payment_method', 'transaction_id', 'remarks']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select ems-input'}),
            'course': forms.Select(attrs={'class': 'form-select ems-input'}),
            'fee_title': forms.TextInput(attrs={'class': 'form-control ems-input', 'placeholder': 'e.g. Semester 1 Tuition Fee'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control ems-input', 'placeholder': '5000'}),
            'status': forms.Select(attrs={'class': 'form-select ems-input'}),
            'payment_method': forms.Select(attrs={'class': 'form-select ems-input'}),
            'transaction_id': forms.TextInput(attrs={'class': 'form-control ems-input', 'placeholder': 'Optional UPI/Txn ID'}),
            'remarks': forms.Textarea(attrs={'class': 'form-control ems-input', 'rows': 2, 'placeholder': 'Optional notes'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = User.objects.filter(role__iexact='student').order_by('first_name', 'username')