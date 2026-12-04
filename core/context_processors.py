from django.conf import settings as dj_settings
from django.db.utils import DatabaseError
from django.core.cache import cache
from django.utils import timezone

from .models import SiteAppearance, SiteSettings
from .recaptcha import get_recaptcha_config
from .themes import build_theme_context


def _popup(request, cfg):
    """Popup content for the home page only. {amount} is replaced with the LIVE free-shipping threshold,
    and a free-shipping message is never shown while free shipping is switched off."""
    if not cfg.popup_enabled:
        return None
    match = getattr(request, "resolver_match", None)
    if not match or match.view_name != "core:home":
        return None
    from .templatetags.melvia import number
    texts = {"heading": cfg.popup_heading, "text": cfg.popup_text}
    for key, value in texts.items():
        if "{amount}" in value:
            if not cfg.free_shipping_threshold:
                return None
            texts[key] = value.replace("{amount}", number(cfg.free_shipping_threshold))
    if not texts["heading"] and not texts["text"]:
        return None
    # The free-shipping CTA is intentionally a close-only action. It must not
    # navigate away from the visitor's current position on the home page.
    return {**texts, "button": "مشاهده محصولات", "delay": cfg.popup_delay_seconds}


def _global_hunt_ticket(request, specs, found):
    """Create a ticket for additional admin-configured paths not wired to a template tag."""
    from wheel import hunt
    from django.urls import reverse
    built_in = set(hunt.KEYS)
    current_path = getattr(request, "path", "/")
    for item in specs:
        if item["key"] in built_in or item["key"] in found:
            continue
        if item.get("url") == current_path:
            side = "left" if __import__("secrets").randbelow(2) == 0 else "right"
            offset = 4 + __import__("secrets").randbelow(90)
            return {"action": reverse("wheel:ticket"), "token": hunt.make_token(item["key"]),
                    "side": side, "offset": offset}
    return None


def _hunt(request, enabled=True):
    """Shared ticket-hunt and inline-wheel data for every storefront page."""
    from django.urls import reverse
    from wheel import hunt

    found = set(hunt.found_keys(request))
    defaults = {
        "home": reverse("core:home"),
        "shop": reverse("catalog:list"),
        "product": reverse("catalog:list"),
        "about": reverse("core:page", args=["about"]),
        "contact": reverse("support:new"),
    }
    try:
        from catalog.models import Product
        from wheel.models import HuntSettings, Prize
        product_url = cache.get("melvia:hunt-product-url:v1")
        if product_url is None:
            product = Product.objects.filter(status=Product.ACTIVE).order_by("-created_at", "-pk").first()
            product_url = product.get_absolute_url() if product else ""
            cache.set("melvia:hunt-product-url:v1", product_url, 120)
        if product_url:
            defaults["product"] = product_url
        specs = hunt.page_specs()
        pages = []
        for item in specs:
            # The product-ticket destination always follows the newest active product;
            # old seeded/admin URLs may point to a deleted or unpublished product.
            if item["key"] == "product":
                page_url = defaults["product"]
            else:
                page_url = item["url"] or defaults.get(item["key"], "/")
            pages.append({"key": item["key"], "label": item["label"],
                          "url": page_url, "found": item["key"] in found})
        prizes = []
        settings_obj = HuntSettings.load()
        if enabled:
            empty = Prize.objects.filter(kind=Prize.NONE).order_by("id").first()
            if empty is None:
                empty = Prize.objects.create(label="پوچ", kind=Prize.NONE, weight=0, color="#4d4d4d", is_active=True)
            elif not empty.is_active:
                empty.is_active = True
                empty.save(update_fields=["is_active"])
            prizes = cache.get("melvia:wheel-prizes:v1")
            if prizes is None:
                prizes = list(Prize.objects.filter(is_active=True).values("id", "label", "color"))
                cache.set("melvia:wheel-prizes:v1", prizes, 120)
    except DatabaseError:  # first boot before migrations
        specs = hunt.page_specs()
        pages = [{"key": item["key"], "label": item["label"], "url": defaults.get(item["key"], "/"),
                  "found": item["key"] in found} for item in specs]
        prizes = []
        settings_obj = None

    from django.core import signing
    try:
        hint_used = request.get_signed_cookie("melvia_hunt_hint", default="") == "used"
    except signing.BadSignature:
        hint_used = False
    from wheel.services import MAX_SPINS_PER_PHONE
    spins_used = int(request.session.get("hunt_spins", 0))
    total = len(pages)
    return {
        "hunt_found": len(found),
        "hunt_total": total,
        "hunt_unlocked": total > 0 and len(found) == total,
        "hunt_hint_used": hint_used,
        "hunt_pages": pages,
        "hunt_prizes": prizes,
        "hunt_spins_left": max(0, MAX_SPINS_PER_PHONE - spins_used),
        "hunt_spins_used": spins_used,
        "hunt_spin_phone": request.session.get("hunt_spin_phone", ""),
        "hunt_settings": settings_obj,
        "hunt_settings_data": {
            "sound": bool(settings_obj and settings_obj.celebration_sound_enabled),
            "demo_title": settings_obj.demo_result_title if settings_obj else "چرخش آزمایشی: پوچ 😅",
            "demo_text": settings_obj.demo_result_text if settings_obj else "این فقط یک چرخش نمایشی است؛ حالا یک شانس واقعی داری!",
            "second_chance_text": settings_obj.second_chance_text if settings_obj else "این بار جایزه‌ای به دست نیامد.",
        },
        "hunt_global_ticket": _global_hunt_ticket(request, specs, found),
    }


def site(request):
    # The progressive homepage fragment supplies its own site settings and only
    # needs the current visitor's favourite state. Skip global seasonal, popup,
    # ticket and wheel queries for this small HTML response.
    match = getattr(request, "resolver_match", None)
    if match and match.view_name in {"core:welcome_game", "core:welcome_verify"}:
        # The standalone welcome gate uses no storefront context. Avoid loading
        # site settings, catalogue, wheel prizes and ticket data before it renders.
        return {}
    if match and match.view_name == "core:home_deferred":
        user = getattr(request, "user", None)
        if getattr(user, "is_authenticated", False):
            try:
                from catalog.models import ProductFavorite
                favorite_ids = set(ProductFavorite.objects.filter(
                    visitor_key=f"user:{user.pk}"
                ).values_list("product_id", flat=True))
            except DatabaseError:
                favorite_ids = set()
        else:
            favorite_ids = set()
        from .themes import get_current_seasonal_discount_percent
        return {"fav_ids": favorite_ids,
                "occasion_discount_percent": get_current_seasonal_discount_percent()}

    try:
        cfg = SiteSettings.load()
    except DatabaseError:  # before first migrate
        cfg = SiteSettings()
    try:
        appearance = SiteAppearance.load()
    except DatabaseError:  # before the seasonal appearance migration
        appearance = None
    seasonal_theme = build_theme_context(appearance, request, timezone.localdate())
    cart = request.session.get("cart", {})
    count = sum(int(q) for q in cart.values()) if isinstance(cart, dict) else 0
    if cfg.announcement_text:
        announcement = cfg.announcement_text
    elif cfg.free_shipping_threshold:
        from .templatetags.melvia import number
        announcement = f"ارسال رایگان برای خریدهای بالای {number(cfg.free_shipping_threshold)} تومان"
    else:
        announcement = "به ملویا خوش آمدید"
    if getattr(request.user, "is_authenticated", False):
        try:
            from catalog.models import ProductFavorite
            favorite_ids = set(ProductFavorite.objects.filter(
                visitor_key=f"user:{request.user.pk}"
            ).values_list("product_id", flat=True))
        except DatabaseError:
            favorite_ids = set()
    else:
        favorite_ids = set()
    # Make the public reCAPTCHA site key available only on the two forms that
    # actually render the checkbox. The welcome mini-game is NOT a CAPTCHA.
    match = getattr(request, "resolver_match", None)
    captcha_view = bool(match and match.view_name in {"accounts:login", "accounts:register"})
    recaptcha_site_key = ""
    if captcha_view:
        try:
            captcha_enabled, public_site_key, _ = get_recaptcha_config()
            if captcha_enabled:
                recaptcha_site_key = public_site_key
        except DatabaseError:
            recaptcha_site_key = ""

    return {
        "site_cfg": cfg,
        "seasonal_theme": seasonal_theme,
        "occasion_discount_percent": seasonal_theme.get("discount_percent", 0),
        "cart_count": count,
        "announcement": announcement,
        "fav_ids": favorite_ids,
        "FONTS_CDN": dj_settings.FONTS_CDN,
        "recaptcha_site_key": recaptcha_site_key,
        "popup": _popup(request, cfg),
        **_hunt(request, cfg.wheel_enabled),
    }
