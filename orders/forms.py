from django import forms

from core.utils import is_valid_phone, normalize_phone

from .models import Order


class CheckoutForm(forms.Form):
    def __init__(self, *args, payment_choices=None, **kwargs):
        super().__init__(*args, **kwargs)
        if payment_choices is not None:
            self.fields["payment_method"].choices = payment_choices

    full_name = forms.CharField(label="نام و نام خانوادگی", max_length=120)
    phone = forms.CharField(label="شماره موبایل", max_length=20, widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "09123456789", "dir": "ltr"}))
    province = forms.CharField(label="استان", max_length=60)
    city = forms.CharField(label="شهر", max_length=60)
    address = forms.CharField(label="نشانی کامل", widget=forms.Textarea(attrs={"rows": 3}))
    postal_code = forms.CharField(label="کد پستی", max_length=10, required=False, widget=forms.TextInput(attrs={"inputmode": "numeric", "dir": "ltr"}))
    payment_method = forms.ChoiceField(label="روش پرداخت", choices=Order.ONLINE_PAYMENT_METHODS, widget=forms.RadioSelect, initial=Order.COD)
    note = forms.CharField(label="توضیحات (اختیاری)", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    accept_terms = forms.BooleanField(
        label="شرایط و قوانین خرید را خوانده‌ام و می‌پذیرم.", required=True,
        error_messages={"required": "برای ثبت سفارش، پذیرش شرایط و قوانین خرید لازم است."},
    )

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not is_valid_phone(phone):
            raise forms.ValidationError("شماره موبایل معتبر نیست (مثال: 09123456789).")
        return phone


class TrackForm(forms.Form):
    code = forms.CharField(label="کد رهگیری سفارش", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "placeholder": "ML-XXXXXXXX"}))
    phone = forms.CharField(label="شماره موبایل ثبت‌شده در سفارش", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}))
