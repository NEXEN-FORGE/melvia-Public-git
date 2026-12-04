"""Tiny cache-based rate limiter (use Redis via REDIS_URL when running several workers)."""
import hashlib
import ipaddress

from django.conf import settings
from django.core.cache import cache


def client_ip(request) -> str:
    """Resolve the client IP safely. Trust X-Real-IP only behind a proxy that overwrites it."""
    if getattr(settings, "TRUST_PROXY", False):
        forwarded = (request.META.get("HTTP_X_REAL_IP") or "").strip()
        if forwarded:
            try:
                return str(ipaddress.ip_address(forwarded))
            except ValueError:
                pass
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def ip_hash(request) -> str:
    return hashlib.sha256((client_ip(request) + settings.SECRET_KEY).encode()).hexdigest()[:32]


def hit(scope: str, ident: str, limit: int, window: int) -> bool:
    """Count one attempt. Returns True while the caller is still within `limit` per `window` seconds."""
    subject = hashlib.sha256((str(ident) + settings.SECRET_KEY).encode()).hexdigest()[:32]
    key = f"rl:{scope}:{subject}"
    if cache.add(key, 1, window):
        return True
    try:
        return cache.incr(key) <= limit
    except ValueError:  # key expired between add() and incr()
        cache.set(key, 1, window)
        return True
