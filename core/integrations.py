"""Runtime integration configuration with environment overrides and encrypted DB fallback."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _db_settings():
    """Load the singleton settings row without making pre-migration startup fail."""
    try:
        from .models import IntegrationSettings
        return IntegrationSettings.load()
    except Exception:
        return None


def _db_value(db, name: str, default=""):
    return getattr(db, name, default) if db is not None else default


def _text(name: str, db, field: str, default: str = "") -> str:
    env_value = os.environ.get(name, "").strip()
    if env_value:
        return env_value
    db_value = str(_db_value(db, field, "") or "").strip()
    return db_value or default


def _flag(name: str, db, field: str, default: bool = False) -> bool:
    if name in os.environ:
        return _bool(name, default)
    if db is not None:
        return bool(_db_value(db, field, default))
    return default


def _secret(db, env_names: tuple[str, ...], field: str) -> str:
    for env_name in env_names:
        value = os.environ.get(env_name, "").strip()
        if value:
            return value
    if db is not None:
        try:
            return db.get_secret(field)
        except Exception:
            return ""
    return ""


@dataclass(frozen=True)
class IntegrationConfig:
    zarinpal_enabled: bool
    zarinpal_sandbox: bool
    snappay_enabled: bool
    snappay_base_url: str
    sms_provider: str
    sms_enabled: bool
    sms_order_notifications: bool
    sms_api_url: str
    sms_sender_line: str
    sms_timeout: int
    mediana_enabled: bool
    mediana_api_url: str
    mediana_otp_pattern_code: str
    mediana_timeout: int
    shipping_api_enabled: bool
    shipping_carrier_name: str
    shipping_api_url: str
    shipping_auth_header: str
    shipping_auth_prefix: str
    shipping_http_method: str
    shipping_tracking_path: str
    shipping_payload_template: str
    shipping_timeout: int

    def get_secret(self, legacy_field_name: str) -> str:
        names = {
            "zarinpal_merchant_enc": ("ZARINPAL_MERCHANT_ID",),
            "snappay_client_id_enc": ("SNAPPAY_CLIENT_ID",),
            "snappay_client_secret_enc": ("SNAPPAY_CLIENT_SECRET",),
            "snappay_username_enc": ("SNAPPAY_USERNAME",),
            "snappay_password_enc": ("SNAPPAY_PASSWORD",),
            "sms_api_key_enc": ("SMS_API_KEY",),
            "mediana_api_key_enc": ("MEDIANA_API_KEY",),
            "shipping_api_token_enc": ("AMADAST_API_KEY", "SHIPPING_API_TOKEN"),
            "recaptcha_secret_enc": ("RECAPTCHA_SECRET_KEY",),
        }
        for env_name in names.get(legacy_field_name, ()):
            value = os.environ.get(env_name, "").strip()
            if value:
                return value
        try:
            from .models import IntegrationSettings
            return IntegrationSettings.load().get_secret(legacy_field_name)
        except Exception:
            return ""

    def has_secret(self, legacy_field_name: str) -> bool:
        return bool(self.get_secret(legacy_field_name))


def get_integrations() -> IntegrationConfig:
    """Build an immutable provider config; environment values override encrypted DB settings."""
    db = _db_settings()

    zarinpal_id = _secret(db, ("ZARINPAL_MERCHANT_ID",), "zarinpal_merchant_enc")
    snap_ids = [
        _secret(db, ("SNAPPAY_CLIENT_ID",), "snappay_client_id_enc"),
        _secret(db, ("SNAPPAY_CLIENT_SECRET",), "snappay_client_secret_enc"),
        _secret(db, ("SNAPPAY_USERNAME",), "snappay_username_enc"),
        _secret(db, ("SNAPPAY_PASSWORD",), "snappay_password_enc"),
    ]
    snap_credentials = all(snap_ids)

    sms_api_key = _secret(db, ("SMS_API_KEY",), "sms_api_key_enc")
    mediana_key = _secret(db, ("MEDIANA_API_KEY",), "mediana_api_key_enc")
    mediana_pattern = _text("MEDIANA_OTP_PATTERN_CODE", db, "mediana_otp_pattern_code")
    sms_provider = os.environ.get("SMS_PROVIDER", "").strip().lower()
    if not sms_provider:
        stored_provider = str(_db_value(db, "sms_provider", "generic") or "generic").strip().lower()
        env_has_mediana = bool(os.environ.get("MEDIANA_API_KEY", "").strip())
        sms_provider = "mediana" if env_has_mediana and not os.environ.get("SMS_PROVIDER") else stored_provider
    if sms_provider not in {"mediana", "generic"}:
        sms_provider = "generic"

    mediana_url = _text("MEDIANA_API_URL", db, "mediana_api_url", "https://api.mediana.ir").rstrip("/")
    mediana_timeout = _int("MEDIANA_TIMEOUT", int(_db_value(db, "mediana_timeout", 8) or 8), 3, 20)
    env_has_sms_credentials = bool(
        os.environ.get("SMS_API_KEY", "").strip() or os.environ.get("MEDIANA_API_KEY", "").strip()
    )
    if "SMS_ENABLED" in os.environ:
        sms_enabled = _bool("SMS_ENABLED", False)
    elif env_has_sms_credentials:
        sms_enabled = True
    else:
        sms_enabled = bool(_db_value(db, "sms_enabled", False))
    mediana_default = bool(sms_enabled and sms_provider == "mediana" and mediana_key and mediana_pattern)
    if "MEDIANA_ENABLED" in os.environ:
        mediana_enabled = _bool("MEDIANA_ENABLED", mediana_default) and bool(mediana_key)
    else:
        mediana_enabled = mediana_default

    # Shipping carrier fields can be configured either through environment variables
    # or the superuser-only integrations page. Provider-specific formats still need
    # to match the carrier's official API documentation.
    shipping_url = (
        os.environ.get("AMADAST_API_URL", "").strip()
        or os.environ.get("SHIPPING_API_URL", "").strip()
        or _text("", db, "shipping_api_url")
    )
    shipping_token = _secret(db, ("AMADAST_API_KEY", "SHIPPING_API_TOKEN"), "shipping_api_token_enc")
    shipping_default_enabled = bool(shipping_url and shipping_token)
    if "AMADAST_ENABLED" in os.environ:
        shipping_enabled = _bool("AMADAST_ENABLED", shipping_default_enabled)
    elif "SHIPPING_API_ENABLED" in os.environ:
        shipping_enabled = _bool("SHIPPING_API_ENABLED", shipping_default_enabled)
    elif (
        (os.environ.get("AMADAST_API_KEY", "").strip() or os.environ.get("SHIPPING_API_TOKEN", "").strip())
        and shipping_url
    ):
        shipping_enabled = True
    elif db is not None:
        shipping_enabled = bool(db.shipping_api_enabled)
    else:
        shipping_enabled = shipping_default_enabled
    shipping_enabled = shipping_enabled and shipping_default_enabled

    carrier_name = (
        os.environ.get("AMADAST_CARRIER_NAME", "").strip()
        or os.environ.get("SHIPPING_CARRIER_NAME", "").strip()
        or _text("", db, "shipping_carrier_name", "شرکت حمل")
    )[:60]
    auth_header = (
        os.environ.get("AMADAST_AUTH_HEADER", "").strip()
        or os.environ.get("SHIPPING_AUTH_HEADER", "").strip()
        or _text("", db, "shipping_auth_header", "Authorization")
        or "Authorization"
    )
    raw_prefix = (
        os.environ.get("AMADAST_AUTH_PREFIX", "").strip()
        or os.environ.get("SHIPPING_AUTH_PREFIX", "").strip()
        or _text("", db, "shipping_auth_prefix", "Bearer")
    ).strip()
    shipping_prefix = raw_prefix + " " if raw_prefix else ""
    method = (
        os.environ.get("AMADAST_HTTP_METHOD", "").strip()
        or os.environ.get("SHIPPING_HTTP_METHOD", "").strip()
        or _text("", db, "shipping_http_method", "POST")
    ).upper()
    if method not in {"POST", "PUT"}:
        method = "POST"
    tracking_path = (
        os.environ.get("AMADAST_TRACKING_PATH", "").strip()
        or os.environ.get("SHIPPING_TRACKING_PATH", "").strip()
        or _text("", db, "shipping_tracking_path", "data.trackingCode")
    )
    payload_template = (
        os.environ.get("AMADAST_PAYLOAD_TEMPLATE", "").strip()
        or os.environ.get("SHIPPING_PAYLOAD_TEMPLATE", "").strip()
        or _text("", db, "shipping_payload_template")
    )
    if not payload_template:
        payload_template = (
            '{"order_id":"{tracking_code}","name":"{full_name}","mobile":"{phone}",'
            '"province":"{province}","city":"{city}","address":"{address}",'
            '"postal_code":"{postal_code}","amount":"{total}","items":"{items}"}'
        )
    shipping_timeout = _int(
        "AMADAST_TIMEOUT" if "AMADAST_TIMEOUT" in os.environ else "SHIPPING_TIMEOUT",
        int(_db_value(db, "shipping_timeout", 12) or 12), 3, 30,
    )

    if "ZARINPAL_ENABLED" in os.environ:
        zarinpal_enabled = _bool("ZARINPAL_ENABLED", False)
    elif os.environ.get("ZARINPAL_MERCHANT_ID", "").strip():
        zarinpal_enabled = True
    else:
        zarinpal_enabled = bool(_db_value(db, "zarinpal_enabled", False))
    if "SNAPPAY_ENABLED" in os.environ:
        snappay_enabled = _bool("SNAPPAY_ENABLED", False)
    elif any(os.environ.get(name, "").strip() for name in (
        "SNAPPAY_CLIENT_ID", "SNAPPAY_CLIENT_SECRET", "SNAPPAY_USERNAME", "SNAPPAY_PASSWORD"
    )):
        snappay_enabled = snap_credentials
    else:
        snappay_enabled = bool(_db_value(db, "snappay_enabled", False))

    return IntegrationConfig(
        zarinpal_enabled=zarinpal_enabled and bool(zarinpal_id),
        zarinpal_sandbox=_flag("ZARINPAL_SANDBOX", db, "zarinpal_sandbox", True),
        snappay_enabled=snappay_enabled and snap_credentials,
        snappay_base_url=_text("SNAPPAY_BASE_URL", db, "snappay_base_url", "https://staging-api.snapppay.ir").rstrip("/"),
        sms_provider=sms_provider,
        sms_enabled=sms_enabled,
        sms_order_notifications=_flag("SMS_ORDER_NOTIFICATIONS", db, "sms_order_notifications", True),
        sms_api_url=_text("SMS_API_URL", db, "sms_api_url", "https://api.free-sms.ir/v1/send"),
        sms_sender_line=_text("SMS_SENDER_LINE", db, "sms_sender_line"),
        sms_timeout=_int("SMS_TIMEOUT", int(_db_value(db, "sms_timeout", 6) or 6), 3, 20),
        mediana_enabled=mediana_enabled,
        mediana_api_url=mediana_url,
        mediana_otp_pattern_code=mediana_pattern,
        mediana_timeout=mediana_timeout,
        shipping_api_enabled=shipping_enabled,
        shipping_carrier_name=carrier_name or "شرکت حمل",
        shipping_api_url=shipping_url,
        shipping_auth_header=auth_header,
        shipping_auth_prefix=shipping_prefix,
        shipping_http_method=method,
        shipping_tracking_path=tracking_path,
        shipping_payload_template=payload_template,
        shipping_timeout=shipping_timeout,
    )
