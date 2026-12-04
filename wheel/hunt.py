"""Ticket hunt helpers. The five supported storefront ticket slots are admin-configurable."""
import secrets

from django.core import signing
from django.core.cache import cache
from django.db.utils import DatabaseError, OperationalError, ProgrammingError

DEFAULT_PAGES = [
    ("home", "صفحه‌ی اصلی"),
    ("shop", "فروشگاه"),
    ("product", "صفحه‌ی یک محصول"),
    ("about", "درباره‌ی ما"),
    ("contact", "تماس با ما"),
]
# Kept for compatibility with existing tests and session data.
PAGES = DEFAULT_PAGES
KEYS = [k for k, _ in PAGES]
TOTAL = len(KEYS)
SALT = "melvia-hunt-ticket"
TOKEN_MAX_AGE = 60 * 60


def page_specs():
    """Return cached active editable pages; use safe defaults before migrations exist."""
    key = "melvia:hunt-pages:v1"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        from .models import HuntPage
        rows = list(HuntPage.objects.filter(is_active=True).order_by("sort_order", "id"))
        specs = ([{"key": row.key, "label": row.label, "url": row.url_path} for row in rows]
                 if rows else [{"key": k, "label": label, "url": ""} for k, label in DEFAULT_PAGES])
    except (DatabaseError, OperationalError, ProgrammingError):
        specs = [{"key": k, "label": label, "url": ""} for k, label in DEFAULT_PAGES]
    cache.set(key, specs, 120)
    return specs


def active_keys() -> list[str]:
    return [item["key"] for item in page_specs()]


def found_keys(request) -> list[str]:
    stored = request.session.get("hunt_found", [])
    active = active_keys()
    return [key for key in active if key in stored]


def found_count(request) -> int:
    return len(found_keys(request))


def unlocked(request) -> bool:
    total = len(active_keys())
    return total > 0 and found_count(request) == total


def make_token(page: str) -> str:
    return signing.dumps({"p": page, "n": secrets.token_hex(4)}, salt=SALT)


def read_token(token: str) -> str | None:
    try:
        data = signing.loads(token or "", salt=SALT, max_age=TOKEN_MAX_AGE)
    except signing.BadSignature:  # includes SignatureExpired
        return None
    page = data.get("p") if isinstance(data, dict) else None
    return page if page in active_keys() else None
