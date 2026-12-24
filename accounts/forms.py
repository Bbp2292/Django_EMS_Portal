from django import forms


class StudentExcelImportForm(forms.Form):
    excel_file = forms.FileField(
        label="Select Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'class': 'form-control bg-body-tertiary border-secondary text-white',
            'accept': '.xlsx',
        })
    )

    def clean_excel_file(self):
        file = self.cleaned_data.get('excel_file')
        if file and not file.name.endswith('.xlsx'):
            raise forms.ValidationError("Sirf .xlsx (Excel) file hi upload karein.")
        return file