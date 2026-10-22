from django import forms


class CreateEmployeeForm(forms.Form):
    display_name = forms.CharField(label="ชื่อผู้บันทึก", max_length=255)
    alias = forms.CharField(label="ชื่อใน Google Sheets", max_length=255)


class EditEmployeeForm(forms.Form):
    display_name = forms.CharField(label="ชื่อผู้บันทึก", max_length=255)
    aliases = forms.CharField(label="ชื่อใน Google Sheets (หนึ่งชื่อต่อบรรทัด)", widget=forms.Textarea(attrs={"rows": 4}), max_length=10000)
    active = forms.BooleanField(label="เปิดใช้งาน", required=False)
    expected_version = forms.IntegerField(widget=forms.HiddenInput, min_value=0)
