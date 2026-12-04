from django import forms

from core.utils import is_valid_phone, normalize_phone

from .models import Ticket


class NewTicketForm(forms.Form):
    name = forms.CharField(label="نام و نام خانوادگی", max_length=120)
    phone = forms.CharField(label="شماره موبایل", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel", "placeholder": "09123456789"}))
    email = forms.EmailField(label="ایمیل (اختیاری)", required=False)
    category = forms.ChoiceField(label="موضوع", choices=Ticket.SUBJECTS)
    title = forms.CharField(label="عنوان", max_length=160)
    order_code = forms.CharField(label="کد رهگیری سفارش (اختیاری)", max_length=14, required=False, widget=forms.TextInput(attrs={"dir": "ltr"}))
    body = forms.CharField(label="شرح درخواست", max_length=3000, widget=forms.Textarea(attrs={"rows": 5}))
    website = forms.CharField(required=False, widget=forms.HiddenInput)  # honeypot

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not is_valid_phone(phone):
            raise forms.ValidationError("شماره موبایل معتبر نیست.")
        return phone

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("spam")
        return ""


class TrackTicketForm(forms.Form):
    number = forms.CharField(label="شماره تیکت", max_length=14, widget=forms.TextInput(attrs={"dir": "ltr", "placeholder": "TK-XXXXXXX"}))
    phone = forms.CharField(label="شماره موبایل ثبت‌شده", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}))


class ReplyForm(forms.Form):
    body = forms.CharField(label="پاسخ شما", max_length=3000, widget=forms.Textarea(attrs={"rows": 4}))
