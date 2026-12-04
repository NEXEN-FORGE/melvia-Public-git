"""Application middleware for coarse flood limiting and the welcome-game gate."""
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string

from .ratelimit import client_ip, hit


SEARCH_CRAWLER_MARKERS = (
    "googlebot", "bingbot", "duckduckbot", "yandexbot", "baiduspider",
    "slurp", "applebot", "facebookexternalhit", "facebot", "twitterbot",
    "linkedinbot", "whatsapp",
)


def is_search_crawler(request):
    """Allow common search/social preview crawlers to read public pages and the sitemap."""
    user_agent = (request.META.get("HTTP_USER_AGENT") or "").lower()
    return any(marker in user_agent for marker in SEARCH_CRAWLER_MARKERS)


class BasicFloodProtectionMiddleware:
    """Return a clear 429 page when one client IP exceeds the configured request budget.

    For multiple Gunicorn workers, configure REDIS_URL so all workers share the same
    counters. This application-level limiter is an additional safeguard, not a
    substitute for a reverse-proxy/CDN rate limiter against volumetric attacks.
    """
    LIMIT = getattr(settings, "HTTP_RATE_LIMIT", 240)
    WINDOW_SECONDS = getattr(settings, "HTTP_RATE_WINDOW_SECONDS", 60)
    STATIC_PREFIXES = ("/static/", "/public/", "/media/")
    EXEMPT_PATHS = {"/favicon.ico", "/robots.txt", "/sitemap.xml", "/healthz", "/_health/"}
    EXEMPT_PREFIXES = ("/orders/payment/callback/",)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info or "/"
        ip = client_ip(request)
        if ip in getattr(settings, "BLOCKED_CLIENT_IPS", set()):
            return HttpResponse("دسترسی از این آدرس محدود شده است.", status=403)
        is_exempt = (
            path in self.EXEMPT_PATHS
            or path.startswith(self.STATIC_PREFIXES)
            or path.startswith(self.EXEMPT_PREFIXES)
        )
        if not is_exempt and not hit(
            "global-http", client_ip(request), self.LIMIT, self.WINDOW_SECONDS
        ):
            html = render_to_string("429.html", {"retry_after": self.WINDOW_SECONDS})
            response = HttpResponse(html, status=429, content_type="text/html; charset=utf-8")
            response["Retry-After"] = str(self.WINDOW_SECONDS)
            response["Cache-Control"] = "no-store, private"
            response["X-Content-Type-Options"] = "nosniff"
            return response
        return self.get_response(request)


class WelcomeGameGateMiddleware:
    """Gate storefront pages with a short-lived signed, HttpOnly browser cookie.

    The pass stays out of public URLs so category links remain short and safe to
    share. This is a playful entry gate, not a CAPTCHA or volumetric DDoS defense.
    """
    EXEMPT_PREFIXES = (
        "/welcome/",
        "/static/",
        "/public/",
        "/media/",
        "/orders/payment/callback/zarinpal/",
        "/orders/payment/callback/snappay/",
    )
    EXEMPT_PATHS = {"/favicon.ico", "/robots.txt", "/sitemap.xml", "/healthz", "/_health/"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            getattr(settings, "TESTING", False)
            or not getattr(settings, "WELCOME_GAME_GATE_ENABLED", True)
            or is_search_crawler(request)
        ):
            return self.get_response(request)

        path = request.path_info or "/"
        if path in self.EXEMPT_PATHS or path.startswith(self.EXEMPT_PREFIXES):
            return self.get_response(request)

        from .welcome import has_tab_pass
        passed = has_tab_pass(request)
        if not passed:
            from django.shortcuts import redirect
            from django.urls import reverse
            from urllib.parse import urlencode
            target = request.get_full_path()
            response = redirect(reverse("core:welcome_game") + "?" + urlencode({"next": target}))
            response["Cache-Control"] = "no-store, private"
            response["Referrer-Policy"] = "strict-origin-when-cross-origin"
            return response

        response = self.get_response(request)
        if not getattr(response, "streaming", False) and "text/html" in response.get("Content-Type", ""):
            response["Cache-Control"] = "private, no-store"
            response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
