"""Generic REST shipping adapter. Carrier-specific payloads are configured from the dashboard."""
from __future__ import annotations

import json

import requests
from urllib.parse import urlsplit

from .integrations import get_integrations


class ShippingAPIError(Exception):
    pass


def _render(value, values):
    if isinstance(value, dict):
        return {k: _render(v, values) for k, v in value.items()}
    if isinstance(value, list):
        return [_render(v, values) for v in value]
    if isinstance(value, str):
        for key, val in values.items():
            token = "{" + key + "}"
            if value == token:
                return val
            value = value.replace(token, str(val))
    return value


def send_order(order):
    cfg = get_integrations()
    token = cfg.get_secret("shipping_api_token_enc")
    from orders.models import Order
    if order.status == Order.CANCELLED:
        raise ShippingAPIError("سفارش لغوشده را نمی‌توان برای ارسال ثبت کرد.")
    if order.shipping_tracking_code:
        raise ShippingAPIError("برای این سفارش کد رهگیری ثبت شده است؛ برای جلوگیری از ثبت مرسوله تکراری، ابتدا وضعیت قبلی را بررسی کن.")
    if order.payment_method in (Order.ZARINPAL, Order.SNAPPAY) and not order.is_paid:
        raise ShippingAPIError("تا پیش از تأیید پرداخت آنلاین، امکان ثبت مرسوله وجود ندارد.")
    if not cfg.shipping_api_enabled or not cfg.shipping_api_url or not token:
        raise ShippingAPIError("اتصال شرکت حمل کامل نیست؛ متغیرهای AMADAST_API_URL و AMADAST_API_KEY (یا معادل SHIPPING_*) را در تنظیمات محیطی وارد کنید.")
    parsed_url = urlsplit(cfg.shipping_api_url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        raise ShippingAPIError("آدرس API شرکت حمل باید یک آدرس HTTPS معتبر باشد.")
    try:
        items = [
            {"name": item.name, "quantity": item.quantity, "unit_price": item.unit_price}
            for item in order.items.all()
        ]
        values = {
            "tracking_code": order.tracking_code, "full_name": order.full_name,
            "phone": order.phone, "province": order.province, "city": order.city,
            "address": order.address, "postal_code": order.postal_code,
            "total": order.total, "items": items,
        }
        template = json.loads(cfg.shipping_payload_template)
        payload = _render(template, values)
    except (ValueError, TypeError) as exc:
        raise ShippingAPIError("قالب JSON ارسال در تنظیمات معتبر نیست.") from exc

    headers = {cfg.shipping_auth_header: f"{cfg.shipping_auth_prefix}{token}", "Accept": "application/json"}
    try:
        headers["Idempotency-Key"] = str(order.tracking_code)
        response = requests.request(
            cfg.shipping_http_method, cfg.shipping_api_url, json=payload, headers=headers,
            timeout=(3, max(3, min(cfg.shipping_timeout, 30))), allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ShippingAPIError(f"پاسخ معتبر از شرکت حمل دریافت نشد ({exc.__class__.__name__}).") from exc

    result = data
    for part in (cfg.shipping_tracking_path or "").split("."):
        if not part:
            continue
        if isinstance(result, dict):
            result = result.get(part)
        elif isinstance(result, list) and part.isdigit():
            result = result[int(part)] if int(part) < len(result) else None
        else:
            result = None
        if result is None:
            break
    if not result:
        raise ShippingAPIError("در پاسخ شرکت حمل، کد رهگیری مطابق مسیر تعریف‌شده پیدا نشد.")
    return str(result)[:60]
