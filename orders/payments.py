"""Server-to-server payment integrations for ZarinPal and SnappPay."""
from __future__ import annotations

import secrets
from urllib.parse import urlsplit

import requests
from django.db import transaction
from django.urls import reverse

from core.integrations import get_integrations

from .models import Order


class PaymentError(Exception):
    pass


def _zarinpal_base(cfg):
    return "https://sandbox.zarinpal.com" if cfg.zarinpal_sandbox else "https://payment.zarinpal.com"


def _json(response):
    if not 200 <= response.status_code < 300:
        raise requests.HTTPError(f"Provider returned HTTP {response.status_code}", response=response)
    try:
        return response.json()
    except ValueError as exc:
        raise PaymentError("پاسخ درگاه پرداخت قابل‌خواندن نبود.") from exc


def _snap_base(cfg):
    """Accept only HTTPS endpoints on the official SnappPay domain."""
    value = (cfg.snappay_base_url or "").rstrip("/")
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (
        parsed.scheme != "https"
        or not host
        or not (host == "snapppay.ir" or host.endswith(".snapppay.ir"))
        or parsed.username
        or parsed.password
    ):
        raise PaymentError("آدرس API اسنپ‌پی باید HTTPS و متعلق به دامنهٔ رسمی اسنپ‌پی باشد.")
    return value


def _snap_token(cfg):
    client_id = cfg.get_secret("snappay_client_id_enc")
    client_secret = cfg.get_secret("snappay_client_secret_enc")
    username = cfg.get_secret("snappay_username_enc")
    password = cfg.get_secret("snappay_password_enc")
    if not all((client_id, client_secret, username, password)):
        raise PaymentError("متغیرهای دسترسی اسنپ‌پی در تنظیمات محیطی Runflare کامل نشده‌اند.")
    url = _snap_base(cfg) + "/api/online/v1/oauth/token"
    try:
        data = _json(requests.post(
            url, auth=(client_id, client_secret),
            data={"grant_type": "password", "username": username, "password": password},
            headers={"Accept": "application/json"}, timeout=(4, 12), allow_redirects=False,
        ))
    except requests.RequestException as exc:
        raise PaymentError("ارتباط با سرویس احراز هویت اسنپ‌پی برقرار نشد.") from exc
    body = _snap_body(data)
    token = body.get("access_token") or body.get("accessToken") or body.get("token")
    if not token:
        raise PaymentError("اسنپ‌پی توکن دسترسی برنگرداند؛ دسترسی‌ها یا IP مجاز را بررسی کن.")
    return token


def _snap_call(cfg, token, method, path, **kwargs):
    headers = kwargs.pop("headers", {})
    headers.update({"Authorization": f"Bearer {token}", "Accept": "application/json"})
    try:
        return _json(requests.request(
            method, _snap_base(cfg) + path, headers=headers, timeout=(4, 30),
            allow_redirects=False, **kwargs
        ))
    except requests.RequestException as exc:
        raise PaymentError("ارتباط با API اسنپ‌پی ناموفق بود.") from exc


def snappay_eligibility(amount_toman: int) -> dict | None:
    """Return provider's dynamic title/description only when eligible; otherwise None."""
    cfg = get_integrations()
    if not cfg.snappay_enabled:
        return None
    try:
        token = _snap_token(cfg)
        data = _snap_call(cfg, token, "GET", "/api/online/offer/v1/eligible", params={"amount": amount_toman * 10})
        body = _snap_body(data)
        eligible = body.get("eligible", body.get("isEligible", False))
        title = body.get("title") or body.get("titleMessage")
        description = body.get("description")
        # SnapPay requires its live, dynamic title and description; never invent copy locally.
        if eligible is True and title and description:
            return {"title": str(title), "description": str(description)}
    except (PaymentError, KeyError, TypeError):
        return None
    return None


def get_online_payment_choices(amount_toman: int) -> tuple[list[tuple[str, str]], dict | None]:
    cfg = get_integrations()
    choices = [(Order.COD, "پرداخت در محل"), (Order.CARD, "کارت‌به‌کارت (تأیید دستی)")]
    if cfg.zarinpal_enabled and cfg.has_secret("zarinpal_merchant_enc"):
        choices.append((Order.ZARINPAL, "پرداخت آنلاین زرین‌پال"))
    eligible = snappay_eligibility(amount_toman)
    if eligible:
        choices.append((Order.SNAPPAY, eligible["title"]))
    return choices, eligible


def start_payment(order: Order, request) -> str:
    cfg = get_integrations()
    if order.payment_method == Order.ZARINPAL:
        merchant = cfg.get_secret("zarinpal_merchant_enc")
        if not cfg.zarinpal_enabled or not merchant:
            raise PaymentError("متغیرهای زرین‌پال در تنظیمات محیطی Runflare فعال یا کامل نیستند.")
        base = _zarinpal_base(cfg)
        callback = request.build_absolute_uri(reverse("orders:zarinpal_callback"))
        payload = {
            "merchant_id": merchant,
            "amount": order.total * 10,  # ZarinPal expects IRR; store prices are Toman.
            "callback_url": callback,
            "description": f"خرید از ملویا - سفارش {order.tracking_code}",
            "metadata": {"mobile": order.phone, "order_id": str(order.pk)},
        }
        try:
            data = _json(requests.post(
                base + "/pg/v4/payment/request.json", json=payload,
                headers={"Accept": "application/json"}, timeout=(4, 15), allow_redirects=False,
            ))
        except requests.RequestException as exc:
            raise PaymentError("ارتباط با زرین‌پال ناموفق بود.") from exc
        result = data.get("data", {})
        if result.get("code") != 100 or not result.get("authority"):
            raise PaymentError("زرین‌پال درخواست پرداخت را نپذیرفت؛ تنظیمات پذیرنده را بررسی کن.")
        order.gateway_authority = str(result["authority"])
        order.save(update_fields=["gateway_authority", "updated_at"])
        return f"{base}/pg/StartPay/{order.gateway_authority}"

    if order.payment_method == Order.SNAPPAY:
        if not cfg.snappay_enabled:
            raise PaymentError("اسنپ‌پی در تنظیمات محیطی Runflare فعال نیست.")
        # Re-check eligibility immediately before creating a payment token.
        eligible = snappay_eligibility(order.total)
        if not eligible:
            raise PaymentError("اسنپ‌پی در حال حاضر برای این مبلغ یا پذیرنده در دسترس نیست.")
        token = _snap_token(cfg)
        transaction_id = f"MLV{order.pk}{secrets.token_hex(5).upper()}"
        callback = request.build_absolute_uri(reverse("orders:snappay_callback"))
        cart_items = [{
            "id": str(item.product_id), "name": item.name, "count": item.quantity,
            "amount": item.unit_price * 10, "category": "beauty", "commissionType": 100,
        } for item in order.items.all()]
        cart_total = (order.subtotal + order.shipping_fee) * 10
        payload = {
            "amount": order.total * 10,
            "discountAmount": order.discount * 10,
            "externalSourceAmount": 0,
            "mobile": order.phone,
            "returnURL": callback,
            "transactionId": transaction_id,
            "cartList": [{
                "cartId": str(order.pk), "totalAmount": cart_total,
                "cartItems": cart_items, "isShipmentIncluded": True, "isTaxIncluded": True,
            }],
        }
        data = _snap_call(cfg, token, "POST", "/api/online/payment/v1/token", json=payload)
        body = _snap_body(data)
        payment_url = body.get("paymentPageUrl") or body.get("payment_page_url")
        payment_token = body.get("paymentToken") or body.get("payment_token")
        parsed_payment_url = urlsplit(str(payment_url or ""))
        if (not payment_token or parsed_payment_url.scheme != "https" or not parsed_payment_url.hostname
                or not (parsed_payment_url.hostname == "snapppay.ir"
                        or parsed_payment_url.hostname.endswith(".snapppay.ir"))):
            raise PaymentError("پاسخ اسنپ‌پی فاقد توکن یا آدرس معتبر صفحه پرداخت است.")
        order.gateway_transaction_id = transaction_id
        order.gateway_payment_token = str(payment_token)
        order.save(update_fields=["gateway_transaction_id", "gateway_payment_token", "updated_at"])
        return str(payment_url)

    raise PaymentError("روش پرداخت آنلاین معتبر نیست.")


def _snap_body(data):
    if not isinstance(data, dict):
        return {}
    body = data.get("response", data)
    if isinstance(body, dict) and isinstance(body.get("data"), dict):
        body = body["data"]
    return body if isinstance(body, dict) else {}


def _snap_success(data) -> bool:
    if not isinstance(data, dict):
        return False
    body = _snap_body(data)
    status = str(body.get("status", "")).upper()
    return bool(
        data.get("successful") is True or data.get("success") is True
        or body.get("successful") is True or body.get("success") is True
        or status in {"SUCCESS", "SUCCESSFUL", "VERIFY", "SETTLE"}
    )


def _snap_status(cfg, access_token: str, payment_token: str, amount_irr: int) -> str:
    """Ask SnapPay for the durable state after a network timeout/ambiguous response."""
    data = _snap_call(
        cfg, access_token, "GET", "/api/online/payment/v1/status",
        params={"paymentToken": payment_token, "amount": amount_irr},
    )
    body = _snap_body(data)
    return str(body.get("status") or body.get("paymentStatus") or body.get("state") or "").upper()


def verify_zarinpal(order: Order, authority: str) -> tuple[bool, str]:
    cfg = get_integrations()
    if order.is_paid:
        return True, order.gateway_reference
    if not authority or authority != order.gateway_authority:
        return False, "شناسه پرداخت با سفارش مطابقت ندارد."
    base = _zarinpal_base(cfg)
    try:
        data = _json(requests.post(
            base + "/pg/v4/payment/verify.json",
            json={"merchant_id": cfg.get_secret("zarinpal_merchant_enc"), "amount": order.total * 10, "authority": authority},
            headers={"Accept": "application/json"}, timeout=(4, 18), allow_redirects=False,
        ))
    except requests.RequestException:
        return False, "بررسی نهایی پرداخت با زرین‌پال انجام نشد."
    result = data.get("data", {})
    if result.get("code") not in (100, 101):
        return False, "پرداخت توسط زرین‌پال تأیید نشد."
    order.is_paid = True
    order.gateway_verified = True
    order.gateway_settled = True
    order.gateway_reference = str(result.get("ref_id", ""))
    order.save(update_fields=["is_paid", "gateway_verified", "gateway_settled", "gateway_reference", "updated_at"])
    return True, order.gateway_reference


@transaction.atomic
def verify_and_settle_snappay(order: Order, transaction_id: str, amount_irr: int, state: str) -> tuple[bool, str]:
    """Verify once, then settle; query durable status after ambiguous network outcomes."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    cfg = get_integrations()
    if order.is_paid and order.gateway_settled:
        return True, order.gateway_reference
    if (not transaction_id or transaction_id != order.gateway_transaction_id
            or str(state).upper() != "OK" or str(amount_irr) != str(order.total * 10)):
        return False, "اطلاعات بازگشت اسنپ‌پی با سفارش مطابقت ندارد."

    if not order.gateway_payment_token:
        return False, "توکن پرداخت ذخیره‌شدهٔ اسنپ‌پی برای این سفارش پیدا نشد."
    access_token = _snap_token(cfg)
    payment_token = order.gateway_payment_token
    amount = order.total * 10

    def record_settled(data=None):
        body = _snap_body(data or {})
        reference = body.get("referenceNumber") or body.get("referenceId") or transaction_id
        order.gateway_verified = True
        order.gateway_settled = True
        order.is_paid = True
        order.gateway_reference = str(reference)
        order.save(update_fields=[
            "gateway_verified", "gateway_settled", "is_paid", "gateway_reference", "updated_at"
        ])
        return True, order.gateway_reference

    # If a prior callback verified this transaction, never call Verify again.
    # If the prior request had an ambiguous result, ask the provider's status API first.
    if not order.gateway_verified:
        status = ""
        if order.gateway_verify_attempted:
            try:
                status = _snap_status(cfg, access_token, payment_token, amount)
            except PaymentError:
                return False, "نتیجه درخواست قبلی Verify مشخص نیست و استعلام اسنپ‌پی در دسترس نیست؛ دوباره بعداً بررسی کن."
            if status == "SETTLE":
                return record_settled()
            if status == "VERIFY":
                order.gateway_verified = True
                order.save(update_fields=["gateway_verified", "updated_at"])
            elif status != "PENDING":
                return False, "وضعیت پرداخت در اسنپ‌پی تأیید نشد."

        if not order.gateway_verified:
            # Persist the attempt before contacting the gateway so a repeated callback
            # cannot blindly issue another Verify when the first response is lost.
            if not order.gateway_verify_attempted:
                order.gateway_verify_attempted = True
                order.save(update_fields=["gateway_verify_attempted", "updated_at"])
            try:
                verified = _snap_call(
                    cfg, access_token, "POST", "/api/online/payment/v1/verify",
                    json={"paymentToken": payment_token},
                )
            except PaymentError:
                try:
                    status = _snap_status(cfg, access_token, payment_token, amount)
                except PaymentError:
                    return False, "پاسخ Verify دریافت نشد و استعلام وضعیت اسنپ‌پی هم ناموفق بود؛ سفارش هنوز پرداخت‌شده نیست."
                if status == "SETTLE":
                    return record_settled()
                if status == "VERIFY":
                    order.gateway_verified = True
                    order.save(update_fields=["gateway_verified", "updated_at"])
                elif status == "PENDING":
                    try:
                        verified = _snap_call(
                            cfg, access_token, "POST", "/api/online/payment/v1/verify",
                            json={"paymentToken": payment_token},
                        )
                    except PaymentError:
                        return False, "وضعیت پرداخت اسنپ‌پی هنوز قطعی نیست؛ بعداً دوباره استعلام بگیر."
                    if not _snap_success(verified):
                        return False, "اسنپ‌پی پرداخت را تأیید نکرد."
                    order.gateway_verified = True
                    order.save(update_fields=["gateway_verified", "updated_at"])
                else:
                    return False, "وضعیت پرداخت در اسنپ‌پی تأیید نشد."
            else:
                if not _snap_success(verified):
                    try:
                        status = _snap_status(cfg, access_token, payment_token, amount)
                    except PaymentError:
                        return False, "پاسخ Verify معتبر نبود و استعلام وضعیت نیز در دسترس نیست."
                    if status == "SETTLE":
                        return record_settled()
                    if status != "VERIFY":
                        return False, "اسنپ‌پی پرداخت را در مرحله Verify تأیید نکرد."
                order.gateway_verified = True
                order.save(update_fields=["gateway_verified", "updated_at"])

    # Settle is mandatory. Retry only after status confirms the transaction is still VERIFY.
    try:
        settled = _snap_call(
            cfg, access_token, "POST", "/api/online/payment/v1/settle",
            json={"paymentToken": payment_token},
        )
    except PaymentError:
        try:
            status = _snap_status(cfg, access_token, payment_token, amount)
        except PaymentError:
            return False, "Verify انجام شد اما نتیجه Settle قطعی نیست؛ سفارش هنوز پرداخت‌شده ثبت نشده است."
        if status == "SETTLE":
            return record_settled()
        if status != "VERIFY":
            return False, "Verify انجام شد اما اسنپ‌پی تسویه را تأیید نکرد."
        try:
            settled = _snap_call(
                cfg, access_token, "POST", "/api/online/payment/v1/settle",
                json={"paymentToken": payment_token},
            )
        except PaymentError:
            return False, "تسویه اسنپ‌پی هنوز قطعی نیست؛ سفارش پرداخت‌شده علامت نخورد."

    if not _snap_success(settled):
        try:
            status = _snap_status(cfg, access_token, payment_token, amount)
        except PaymentError:
            return False, "پاسخ Settle معتبر نبود و استعلام نهایی هم انجام نشد."
        if status == "SETTLE":
            return record_settled()
        return False, "پرداخت Verify شد اما Settle اسنپ‌پی تأیید نشد؛ سفارش پرداخت‌شده علامت نخورد."
    return record_settled(settled)
