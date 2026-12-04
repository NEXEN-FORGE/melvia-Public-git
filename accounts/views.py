from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.hashers import make_password
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.urls import reverse_lazy
from django.shortcuts import redirect, render
from django.core.cache import cache
from django.conf import settings
from django.views.decorators.http import require_http_methods
import hashlib
import hmac
import secrets
import time

from core.ratelimit import client_ip, hit
from core.utils import normalize_phone

from .forms import (PhoneLoginForm, RegisterForm, RegistrationConfirmForm, PasswordResetRequestForm, PasswordResetConfirmForm, CustomerProfileForm)
from core.sms import send_otp_sms
from core.recaptcha import verify_recaptcha

User = get_user_model()


class SiteLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = PhoneLoginForm
    redirect_authenticated_user = True
    extra_context = {"login_requires_phone_and_password": True}

    def post(self, request, *args, **kwargs):
        if not hit("login", client_ip(request), 8, 600):
            messages.error(request, "تلاش‌های ورود زیاد بود؛ چند دقیقه بعد دوباره امتحان کنید.")
            from django.urls import reverse
            from urllib.parse import urlencode
            next_url = request.POST.get("next", "")
            return redirect(reverse("accounts:login") + ("?" + urlencode({"next": next_url}) if next_url else ""))
        if not verify_recaptcha(request):
            messages.error(request, "بررسی امنیتی کامل نشد؛ دوباره تلاش کنید.")
            from django.urls import reverse
            from urllib.parse import urlencode
            next_url = request.POST.get("next", "")
            return redirect(reverse("accounts:login") + ("?" + urlencode({"next": next_url}) if next_url else ""))
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(60 * 60 * 24 * 7)
        else:
            self.request.session.set_expiry(0)
        return response


def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = RegisterForm(request.POST or None)
    if request.method == "POST":
        if not hit("register", client_ip(request), 5, 3600):
            messages.error(request, "تعداد ثبت‌نام‌ها زیاد است؛ بعداً تلاش کنید.")
        elif not verify_recaptcha(request):
            messages.error(request, "بررسی امنیتی کامل نشد؛ دوباره تلاش کنید.")
            return redirect("accounts:register")
        elif form.is_valid():
            d = form.cleaned_data
            if settings.PHONE_OTP_REQUIRED:
                # Store only a password hash and an HMAC of the OTP in the short-lived cache entry.
                from core.integrations import get_integrations
                cfg = get_integrations()
                if cfg.sms_provider == "mediana" and (not cfg.mediana_enabled or not cfg.mediana_otp_pattern_code):
                    messages.error(request, "سرویس OTP مدیانا هنوز کامل پیکربندی نشده است.")
                else:
                    phone = d["phone"]
                    ident = hashlib.sha256(phone.encode("utf-8")).hexdigest()[:32]
                    if not hit("register-phone", ident, 3, 3600):
                        messages.error(request, "برای این شماره درخواست‌های زیادی ثبت شده است؛ بعداً تلاش کنید.")
                    else:
                        code = f"{secrets.randbelow(1_000_000):06d}"
                        digest = hmac.new(settings.SECRET_KEY.encode("utf-8"), code.encode("ascii"), hashlib.sha256).hexdigest()
                        cache_key = f"melvia:register:pending:{ident}"
                        cache.set(cache_key, {
                            "digest": digest, "phone": phone, "full_name": d["full_name"],
                            "password_hash": make_password(d["password1"]), "attempts": 0,
                            "expires_at": time.time() + 300,
                        }, timeout=300)
                        ok, detail = send_otp_sms(phone, code)
                        if not ok:
                            cache.delete(cache_key)
                            messages.error(request, "ارسال کد تأیید انجام نشد؛ تنظیمات پترن و اعتبار پیامک را بررسی کنید.")
                        else:
                            request.session["pending_registration_phone"] = phone
                            messages.success(request, "کد تأیید برای شماره شما ارسال شد؛ کد تا ۵ دقیقه اعتبار دارد.")
                            return redirect("accounts:register_verify")
            else:
                user = User.objects.create_user(username=d["phone"], password=d["password1"], first_name=d["full_name"])
                login(request, user)
                messages.success(request, "ثبت‌نام انجام شد.")
                return redirect("accounts:profile")
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def register_verify(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    phone = request.session.get("pending_registration_phone", "")
    if not phone:
        return redirect("accounts:register")
    form = RegistrationConfirmForm(request.POST or None)
    ident = hashlib.sha256(phone.encode("utf-8")).hexdigest()[:32]
    cache_key = f"melvia:register:pending:{ident}"
    if request.method == "POST" and form.is_valid():
        if not hit("register-verify", ident, 8, 600):
            messages.error(request, "تعداد تلاش‌ها زیاد بود؛ کمی بعد دوباره امتحان کنید.")
        else:
            entry = cache.get(cache_key)
            if not entry or entry.get("attempts", 0) >= 5:
                cache.delete(cache_key)
                request.session.pop("pending_registration_phone", None)
                messages.error(request, "کد منقضی شده است؛ ثبت‌نام را دوباره آغاز کنید.")
                return redirect("accounts:register")
            digest = hmac.new(settings.SECRET_KEY.encode("utf-8"), form.cleaned_data["code"].encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(digest, entry.get("digest", "")):
                entry["attempts"] = int(entry.get("attempts", 0)) + 1
                remaining = max(1, int(entry.get("expires_at", time.time()) - time.time()))
                cache.set(cache_key, entry, timeout=remaining)
                messages.error(request, "کد واردشده درست نیست.")
            else:
                if User.objects.filter(username=phone).exists():
                    cache.delete(cache_key)
                    request.session.pop("pending_registration_phone", None)
                    messages.error(request, "با این شماره قبلاً حساب ساخته شده است؛ وارد شوید.")
                    return redirect("accounts:login")
                user = User(username=phone, first_name=entry["full_name"])
                user.password = entry["password_hash"]
                user.save()
                cache.delete(cache_key)
                request.session.pop("pending_registration_phone", None)
                login(request, user)
                messages.success(request, "شماره تأیید و ثبت‌نام انجام شد.")
                return redirect("accounts:profile")
    return render(request, "accounts/register_verify.html", {"form": form, "phone": phone})


@login_required
def profile(request):
    """Private customer dashboard: profile details, orders, favourites and support tickets."""
    from catalog.models import Product, ProductFavorite, Review
    from support.models import Ticket

    profile_form = CustomerProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST":
        if profile_form.is_valid():
            profile_form.save()
            messages.success(request, "اطلاعات حساب شما ذخیره شد.")
            return redirect("accounts:profile")
        messages.error(request, "اطلاعات واردشده را بررسی کنید.")

    order_qs = request.user.orders.prefetch_related("items")
    orders_count = order_qs.count()
    orders = order_qs[:5]

    favorite_key = f"user:{request.user.pk}"
    favorite_ids = ProductFavorite.objects.filter(visitor_key=favorite_key).order_by("-created_at")
    favorites_count = favorite_ids.count()
    favorite_products = Product.objects.filter(
        favorite_records__visitor_key=favorite_key, status=Product.ACTIVE
    ).select_related("category", "brand").prefetch_related("variants").distinct()[:4]

    phone = normalize_phone(request.user.username)
    masked_phone = (phone[:4] + "***" + phone[-3:]) if len(phone) == 11 and phone.startswith("09") else request.user.username
    tickets = Ticket.objects.filter(phone=phone).only("number", "title", "status", "updated_at")[:4] if phone else Ticket.objects.none()
    user_reviews = Review.objects.filter(user=request.user).select_related("product").order_by("-created_at")[:5]
    reviews_count = Review.objects.filter(user=request.user).count()
    # Show previously used delivery destinations only to this signed-in customer.
    recent_addresses = []
    seen_addresses = set()
    for order in request.user.orders.exclude(address="").order_by("-created_at")[:12]:
        identity = (order.province, order.city, order.address, order.postal_code)
        if identity not in seen_addresses:
            seen_addresses.add(identity)
            recent_addresses.append(order)
        if len(recent_addresses) >= 3:
            break

    return render(request, "accounts/profile.html", {
        "orders": orders,
        "orders_count": orders_count,
        "favorites_count": favorites_count,
        "favorite_products": favorite_products,
        "tickets": tickets,
        "reviews_count": reviews_count,
        "user_reviews": user_reviews,
        "recent_addresses": recent_addresses,
        "masked_phone": masked_phone,
        "profile_form": profile_form,
    })


class SitePasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, "رمز عبور حساب شما با موفقیت تغییر کرد.")
        return super().form_valid(form)


@require_http_methods(["GET", "POST"])
def password_reset_request(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST":
        if not hit("password-reset-ip", client_ip(request), 3, 3600):
            messages.error(request, "تعداد درخواست‌ها زیاد است؛ یک ساعت دیگر دوباره تلاش کنید.")
        elif form.is_valid():
            username = form.cleaned_data["username"].strip()
            phone = form.cleaned_data["phone"]
            ident = hashlib.sha256(phone.encode("utf-8")).hexdigest()[:32]
            user = User.objects.filter(username=username, is_active=True).first()
            if user and normalize_phone(user.username) == phone and hit("password-reset-phone", ident, 3, 3600):
                code = f"{secrets.randbelow(1_000_000):06d}"
                digest = hmac.new(settings.SECRET_KEY.encode("utf-8"), code.encode("ascii"), hashlib.sha256).hexdigest()
                cache.set(f"melvia:pwreset:{ident}", {"digest": digest, "user_id": user.pk, "attempts": 0, "expires_at": time.time() + 300}, timeout=300)
                ok, detail = send_otp_sms(phone, code)
                if not ok:
                    cache.delete(f"melvia:pwreset:{ident}")
                    messages.error(request, "ارسال پیامک انجام نشد؛ تنظیمات و اعتبار پنل پیامک را بررسی کن.")
                else:
                    request.session["password_reset_phone"] = phone
                    messages.success(request, "اگر اطلاعات حساب درست باشد، کد بازیابی ارسال شده است. کد تا ۵ دقیقه اعتبار دارد.")
                    return redirect("accounts:password_reset_verify")
            else:
                # Same public response prevents account enumeration.
                request.session["password_reset_phone"] = phone
                messages.success(request, "اگر نام کاربری و شماره متعلق به یک حساب فعال باشند، کد بازیابی ارسال می‌شود.")
                return redirect("accounts:password_reset_verify")
    return render(request, "accounts/password_reset_request.html", {"form": form})


@require_http_methods(["GET", "POST"])
def password_reset_verify(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    phone = request.session.get("password_reset_phone", "")
    if not phone:
        return redirect("accounts:password_reset_request")
    form = PasswordResetConfirmForm(request.POST or None)
    ident = hashlib.sha256(phone.encode("utf-8")).hexdigest()[:32]
    key = f"melvia:pwreset:{ident}"
    if request.method == "POST" and form.is_valid():
        entry = cache.get(key)
        if not entry or entry.get("attempts", 0) >= 5:
            cache.delete(key)
            messages.error(request, "کد منقضی شده است؛ دوباره درخواست کد بده.")
        else:
            digest = hmac.new(settings.SECRET_KEY.encode("utf-8"), form.cleaned_data["code"].encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(digest, entry.get("digest", "")):
                entry["attempts"] = int(entry.get("attempts", 0)) + 1
                remaining = max(1, int(entry.get("expires_at", time.time()) - time.time()))
                cache.set(key, entry, timeout=remaining)
                messages.error(request, "کد واردشده درست نیست.")
            else:
                user = User.objects.filter(pk=entry.get("user_id"), is_active=True).first()
                if not user:
                    cache.delete(key)
                    messages.error(request, "حساب پیدا نشد؛ دوباره درخواست کد بده.")
                else:
                    user.set_password(form.cleaned_data["password1"])
                    user.save(update_fields=["password"])
                    cache.delete(key)
                    request.session.pop("password_reset_phone", None)
                    messages.success(request, "رمز عبور با موفقیت تغییر کرد. اکنون وارد حساب شو.")
                    return redirect("accounts:login")
    return render(request, "accounts/password_reset_verify.html", {"form": form, "phone": phone})
