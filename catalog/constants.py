"""Categories that must never exist in this store (business rule)."""
import re

FORBIDDEN_CATEGORY_NAMES = ["مراقبت بدن", "عطر و ادکلن", "مراقبت مو"]
FORBIDDEN_KEYWORDS = ["عطر", "ادکلن", "ادکن"]

INITIAL_CATEGORIES = [
    ("آرایش لب", "lips"),
    ("ابزار آرایشی", "tools"),
    ("مراقبت پوست", "skin"),
    ("آرایش چشم", "eyes"),
    ("آرایش صورت", "face"),
    ("تابلو", "art"),
]


def normalize_text(value: str) -> str:
    value = (value or "").replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").replace("‌", " ")
    return re.sub(r"\s+", " ", value).strip()


def is_forbidden_category(name: str) -> bool:
    n = normalize_text(name)
    if n in {normalize_text(x) for x in FORBIDDEN_CATEGORY_NAMES}:
        return True
    return any(k in n for k in FORBIDDEN_KEYWORDS) or "مراقبت مو" in n or "مراقبت بدن" in n
