import re
import secrets

SAFE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
PHONE_RE = re.compile(r"^09\d{9}$")


def random_code(prefix: str, length: int = 8) -> str:
    return prefix + "".join(secrets.choice(SAFE_ALPHABET) for _ in range(length))


def normalize_digits(value: str) -> str:
    return (value or "").translate(_FA)


def normalize_phone(value: str) -> str:
    """'۰۹۱۲ 345-6789' / '+98 912...' -> '09123456789' (returns cleaned digits even if invalid)."""
    digits = re.sub(r"\D", "", normalize_digits(value))
    if digits.startswith("0098"):
        digits = "0" + digits[4:]
    elif digits.startswith("98") and len(digits) == 12:
        digits = "0" + digits[2:]
    elif len(digits) == 10 and digits.startswith("9"):
        digits = "0" + digits
    return digits


def is_valid_phone(value: str) -> bool:
    return bool(PHONE_RE.match(value or ""))


def unique_code(model, field: str, prefix: str, length: int = 8) -> str:
    while True:
        code = random_code(prefix, length)
        if not model.objects.filter(**{field: code}).exists():
            return code


def safe_back(request, default="/"):
    """Redirect target taken from Referer, only if it points to this host."""
    from django.utils.http import url_has_allowed_host_and_scheme
    target = request.META.get("HTTP_REFERER", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return default
