"""Server-side SMS adapters for Mediana and the legacy generic SMS provider."""
from __future__ import annotations

from urllib.parse import urlsplit

import requests

from .integrations import get_integrations


def _safe_https_url(value: str, expected_host: str | None = None) -> bool:
    parsed = urlsplit(value or "")
    host = (parsed.hostname or "").lower().rstrip(".")
    return (parsed.scheme == "https" and bool(host) and not parsed.username and not parsed.password
            and (expected_host is None or host == expected_host))


def _mediana_headers(api_key: str) -> dict[str, str]:
    return {"X-API-KEY": api_key, "Accept": "application/json", "Content-Type": "application/json"}


def send_otp_sms(phone: str, code: str) -> tuple[bool, str]:
    """Send an OTP with Mediana's documented OTP endpoint, or use legacy SMS as fallback."""
    cfg = get_integrations()
    if cfg.sms_provider == "mediana":
        api_key = cfg.get_secret("mediana_api_key_enc")
        if not cfg.mediana_enabled or not api_key or not cfg.mediana_otp_pattern_code:
            return False, "کلید API مدیانا، کد پترن یا دسترسی OTP هنوز کامل تنظیم نشده است."
        if not _safe_https_url(cfg.mediana_api_url, "api.mediana.ir"):
            return False, "آدرس API مدیانا معتبر نیست."
        try:
            response = requests.post(
                cfg.mediana_api_url + "/sms/v1/send/otp",
                headers=_mediana_headers(api_key),
                json={"patternCode": cfg.mediana_otp_pattern_code, "recipient": phone, "otpCode": code},
                timeout=(3, cfg.mediana_timeout), allow_redirects=False,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return False, "ارتباط با سرویس OTP مدیانا ناموفق بود؛ تنظیمات و اعتبار پنل را بررسی کنید."
        meta = payload.get("meta") if isinstance(payload, dict) else {}
        data = payload.get("data") if isinstance(payload, dict) else {}
        succeeded = isinstance(data, dict) and data.get("succeed") is True
        meta_code = str(meta.get("code", "")).upper() if isinstance(meta, dict) else ""
        if succeeded:
            return True, "درخواست کد تأیید به مدیانا تحویل داده شد."
        return False, "مدیانا درخواست OTP را نپذیرفت؛ کد پترن، پلن API و موجودی را بررسی کنید."

    # Backward-compatible path for projects still using a generic SMS REST provider.
    return send_sms(phone, f"کد بازیابی رمز ملویا: {code} — اعتبار تا ۵ دقیقه")


def send_sms(phone: str, text: str) -> tuple[bool, str]:
    cfg = get_integrations()
    if cfg.sms_provider == "mediana":
        api_key = cfg.get_secret("mediana_api_key_enc")
        if not cfg.mediana_enabled or not api_key:
            return False, "سرویس مدیانا فعال یا پیکربندی نشده است."
        if not _safe_https_url(cfg.mediana_api_url, "api.mediana.ir"):
            return False, "آدرس API مدیانا معتبر نیست."
        try:
            response = requests.post(
                cfg.mediana_api_url + "/sms/v1/send/sms",
                headers=_mediana_headers(api_key),
                json={"type": "Informational", "recipients": [phone], "messageText": text},
                timeout=(3, cfg.mediana_timeout), allow_redirects=False,
            )
            response.raise_for_status()
            # This endpoint may return an empty body on success according to the provider docs.
            if response.content:
                try:
                    payload = response.json()
                except ValueError:
                    payload = None
                if isinstance(payload, dict):
                    meta = payload.get("meta") or {}
                    if payload.get("success") is False or (isinstance(meta, dict) and meta.get("code") not in (None, "OK")):
                        return False, "مدیانا پیامک را نپذیرفت؛ وضعیت خط و پلن را بررسی کنید."
            return True, "درخواست پیامک به مدیانا تحویل داده شد."
        except requests.RequestException:
            return False, "ارتباط با سرویس پیامک مدیانا ناموفق بود."

    api_key = cfg.get_secret("sms_api_key_enc")
    if not cfg.sms_enabled or not api_key:
        return False, "سرویس پیامک فعال یا پیکربندی نشده است."
    if not cfg.sms_sender_line:
        return False, "خط خدماتی ارسال پیامک در تنظیمات محیطی وارد نشده است."
    if not _safe_https_url(cfg.sms_api_url):
        return False, "آدرس API پیامک باید یک آدرس HTTPS معتبر باشد."
    try:
        response = requests.post(
            cfg.sms_api_url,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"line": cfg.sms_sender_line, "to": [phone], "text": text},
            timeout=(3, max(3, min(cfg.sms_timeout, 20))), allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            return False, f"سرویس پیامک پاسخ HTTP {response.status_code} برگرداند."
        payload = response.json() if response.content else {}
        if payload.get("status") in {"failed", "error"} or payload.get("success") is False:
            return False, "ارائه‌دهنده پیامک درخواست را نپذیرفت."
        return True, "پیامک به سرویس ارسال تحویل داده شد."
    except (requests.RequestException, ValueError) as exc:
        return False, f"ارتباط با سرویس پیامک ناموفق بود: {exc.__class__.__name__}"


def send_order_confirmation(order) -> tuple[bool, str]:
    cfg = get_integrations()
    if not cfg.sms_order_notifications:
        return False, "ارسال پیامک سفارش غیرفعال است."
    text = (
        f"{order.full_name} عزیز، سفارش شما در ملویا ثبت شد. "
        f"کد پیگیری: {order.tracking_code} | مبلغ: {order.total:,} تومان"
    )
    return send_sms(order.phone, text)


def test_mediana_connection() -> tuple[bool, str]:
    """Check the saved Mediana API key without sending a billable SMS."""
    cfg = get_integrations()
    api_key = cfg.get_secret("mediana_api_key_enc")
    if not api_key:
        return False, "کلید API مدیانا ذخیره نشده است."
    if not _safe_https_url(cfg.mediana_api_url, "api.mediana.ir"):
        return False, "آدرس API مدیانا معتبر نیست."
    try:
        response = requests.get(
            cfg.mediana_api_url + "/sms/v1/account/lines",
            headers=_mediana_headers(api_key),
            timeout=(3, cfg.mediana_timeout),
            allow_redirects=False,
        )
    except requests.RequestException:
        return False, "ارتباط سرور ملویا با API مدیانا برقرار نشد."

    if response.status_code in (401, 403):
        return False, "مدیانا کلید API را نپذیرفت؛ کلید تازه را از بخش کلیدهای دسترسی کپی کن."
    if not 200 <= response.status_code < 300:
        return False, f"مدیانا پاسخ HTTP {response.status_code} برگرداند؛ دسترسی API و پلن را بررسی کن."
    try:
        payload = response.json()
    except ValueError:
        return False, "پاسخ مدیانا قابل خواندن نبود؛ مستندات یا پاسخ پشتیبانی را بررسی کن."
    lines = payload.get("lines", []) if isinstance(payload, dict) else []
    if isinstance(lines, list) and lines:
        return True, f"اتصال API موفق است؛ {len(lines)} خط ارسال فعال در حساب مدیانا پیدا شد."
    return True, "کلید API پذیرفته شد؛ اما فهرست خط ارسال خالی است. وضعیت خط خدماتی و دسترسی OTP را در پنل مدیانا بررسی کن."
