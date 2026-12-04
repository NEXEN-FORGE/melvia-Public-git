from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from core.utils import is_valid_phone, normalize_phone

User = get_user_model()


class PhoneLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="شماره موبایل",
        required=True,
        widget=forms.TextInput(attrs={
            "dir": "ltr", "inputmode": "tel", "autocomplete": "username",
            "placeholder": "09123456789", "autofocus": True, "required": "required",
        }),
    )
    password = forms.CharField(
        label="رمز عبور",
        required=True,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password", "placeholder": "رمز عبور حساب ملویا", "required": "required",
        }),
    )
    remember_me = forms.BooleanField(label="مرا به خاطر بسپار (حداکثر ۷ روز)", required=False, initial=False)

    def clean_username(self):
        value = self.cleaned_data["username"]
        phone = normalize_phone(value)
        return phone if is_valid_phone(phone) else value.strip()  # staff may log in with a normal username


class RegisterForm(forms.Form):
    full_name = forms.CharField(label="نام و نام خانوادگی", max_length=120)
    phone = forms.CharField(label="شماره موبایل", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}))
    password1 = forms.CharField(label="رمز عبور", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تکرار رمز عبور", widget=forms.PasswordInput)

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not is_valid_phone(phone):
            raise forms.ValidationError("شماره موبایل معتبر نیست.")
        if User.objects.filter(username=phone).exists():
            raise forms.ValidationError("با این شماره قبلاً ثبت‌نام شده است.")
        return phone

    def clean(self):
        data = super().clean()
        if data.get("password1") and data.get("password1") != data.get("password2"):
            self.add_error("password2", "رمزها یکسان نیستند.")
        elif data.get("password1"):
            try:
                validate_password(data["password1"])
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data


class PasswordResetRequestForm(forms.Form):
    username = forms.CharField(label="نام کاربری", max_length=150)
    phone = forms.CharField(label="شماره موبایل ثبت‌شده", max_length=20, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}))

    def clean_username(self):
        value = self.cleaned_data["username"].strip()
        phone = normalize_phone(value)
        return phone if is_valid_phone(phone) else value

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not is_valid_phone(phone):
            raise forms.ValidationError("شماره موبایل معتبر نیست.")
        return phone


class PasswordResetConfirmForm(forms.Form):
    code = forms.CharField(label="کد پیامک‌شده", max_length=6, min_length=6, widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "numeric", "autocomplete": "one-time-code"}))
    password1 = forms.CharField(label="رمز عبور جدید", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تکرار رمز عبور جدید", widget=forms.PasswordInput)

    def clean_code(self):
        from core.utils import normalize_digits
        code = normalize_digits(self.cleaned_data["code"]).strip()
        if not code.isdigit() or len(code) != 6:
            raise forms.ValidationError("کد باید ۶ رقم باشد.")
        return code

    def clean(self):
        data = super().clean()
        if data.get("password1") and data.get("password1") != data.get("password2"):
            self.add_error("password2", "رمزها یکسان نیستند.")
        elif data.get("password1"):
            try:
                validate_password(data["password1"])
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data


class RegistrationConfirmForm(forms.Form):
    code = forms.CharField(
        label="کد تأیید پیامک‌شده", max_length=6, min_length=6,
        widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "numeric", "autocomplete": "one-time-code"}),
    )

    def clean_code(self):
        from core.utils import normalize_digits
        code = normalize_digits(self.cleaned_data["code"]).strip()
        if not code.isdigit() or len(code) != 6:
            raise forms.ValidationError("کد باید ۶ رقم باشد.")
        return code


class CustomerProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        label="نام و نام خانوادگی", max_length=150, required=False,
        widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "نام و نام خانوادگی"}),
    )
    email = forms.EmailField(
        label="ایمیل (اختیاری)", required=False,
        widget=forms.EmailInput(attrs={"dir": "ltr", "autocomplete": "email", "placeholder": "name@example.com"}),
    )

    class Meta:
        model = User
        fields = ("first_name", "email")
