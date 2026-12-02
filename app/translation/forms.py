from django import forms

from .services import MAX_INPUT, TranslationError, validate_text


class TranslationForm(forms.Form):
    thai_text = forms.CharField(
        label="ข้อความภาษาไทย", max_length=MAX_INPUT,
        error_messages={"required": "กรุณากรอกข้อความภาษาไทยที่ต้องการแปล", "max_length": "ข้อความต้องไม่เกิน 3,000 ตัวอักษร"},
        widget=forms.Textarea(attrs={
            "rows": 8, "placeholder": "พิมพ์หรือวางข้อความประกาศภาษาไทยที่นี่…",
            "aria-describedby": "translation-input-help translation-input-errors",
        }),
    )

    def clean_thai_text(self):
        try:
            return validate_text(self.cleaned_data["thai_text"])
        except TranslationError as exc:
            raise forms.ValidationError(str(exc), code=exc.code) from None
