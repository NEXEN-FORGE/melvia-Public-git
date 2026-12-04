"""Google reCAPTCHA v2 checkbox verification (server-side)."""
from __future__ import annotations

from urllib.parse import urlsplit

import requests
from django.conf import settings

from .ratelimit import client_ip

SITEVERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"


def get_recaptcha_config() -> tuple[bool, str, str]:
    """Return active flag, public key and secret (environment overrides DB settings)."""
    try:
        from .models import IntegrationSettings
        db_cfg = IntegrationSettings.load()
    except Exception:
        db_cfg = None

    site_key = (getattr(settings, "RECAPTCHA_SITE_KEY", "") or "").strip()
    secret_key = (getattr(settings, "RECAPTCHA_SECRET_KEY", "") or "").strip()
    if db_cfg is not None:
        site_key = site_key or (db_cfg.recaptcha_site_key or "").strip()
        secret_key = secret_key or db_cfg.get_secret("recaptcha_secret_enc")

    if getattr(settings, "RECAPTCHA_ENABLED_ENV_SET", False):
        enabled = bool(getattr(settings, "RECAPTCHA_ENABLED", False))
    else:
        enabled = bool(getattr(settings, "RECAPTCHA_ENABLED", False) or
                       (db_cfg is not None and db_cfg.recaptcha_enabled))
    return enabled, site_key, secret_key


def verify_recaptcha(request) -> bool:
    """Verify the one-use Google response token. If enabled, fail closed on every error.

    During local development the feature remains off until a key pair is configured.
    Google tokens are short-lived and single-use, so verification happens at form submit.
    """
    enabled, site_key, secret_key = get_recaptcha_config()
    if not enabled:
        return True

    if not site_key or not secret_key:
        return False

    token = (request.POST.get("g-recaptcha-response") or "").strip()
    if not token or len(token) > 4096:
        return False

    try:
        response = requests.post(
            SITEVERIFY_URL,
            data={"secret": secret_key, "response": token, "remoteip": client_ip(request)},
            timeout=(3, 6),
            allow_redirects=False,
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError):
        return False

    if not isinstance(result, dict) or result.get("success") is not True:
        return False

    # Do not accept a token issued for a different host.
    expected_host = (urlsplit(request.build_absolute_uri("/")).hostname or "").lower().rstrip(".")
    returned_host = str(result.get("hostname") or "").lower().rstrip(".")
    return bool(expected_host and returned_host == expected_host)
