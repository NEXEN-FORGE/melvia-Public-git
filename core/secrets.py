"""Encrypt integration credentials at rest using a key derived from Django SECRET_KEY."""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


PREFIX = "fernet:"


def _fernet() -> Fernet:
    secret = (settings.SECRET_KEY or "").encode("utf-8")
    if len(secret) < 16:
        raise RuntimeError("DJANGO_SECRET_KEY باید یک کلید قوی و ثابت باشد.")
    key = base64.urlsafe_b64encode(hashlib.sha256(b"melvia-integrations-v1:" + secret).digest())
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    return PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    value = value or ""
    if not value:
        return ""
    if not value.startswith(PREFIX):
        # Never silently interpret old plaintext as a valid secret.
        return ""
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, RuntimeError):
        return ""


def secret_is_set(value: str) -> bool:
    return bool(value and value.startswith(PREFIX) and decrypt_secret(value))
