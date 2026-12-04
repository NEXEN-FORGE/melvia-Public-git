from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection
from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Q, Sum

from django.http import Http404, HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from catalog.models import Brand, Category, Product
from core.models import Banner, HomepageSection, NewsletterSubscriber, SiteAppearance, SiteSettings
from core.pages import get_pages
from core.ratelimit import client_ip, hit
from core.utils import safe_back
from orders.models import Order


def _homepage_products(section):
    """Build a section queryset from real catalog, order and review data."""
    qs = (Product.objects.filter(status=Product.ACTIVE)
          .select_related("category", "brand")
          .prefetch_related("variants"))
    method = section.selection_method

    if method == "brand":
        if section.brand_id and section.brand.is_active:
            qs = qs.filter(brand_id=section.brand_id)
        elif section.section_type == HomepageSection.SHEGLAM:
            qs = qs.filter(brand__is_active=True, brand__english_name__iexact="SHEGLAM")
        else:
            return Product.objects.none()
        qs = qs.order_by("homepage_order", "-created_at")
    elif method == "category":
        if not section.category_id or not section.category.is_active:
            return Product.objects.none()
        qs = qs.filter(category_id=section.category_id).order_by("homepage_order", "-created_at")
    elif method == "best_selling":
        qualifying = (Q(orderitem__order__is_paid=True) | Q(orderitem__order__status=Order.DELIVERED))
        qualifying &= ~Q(orderitem__order__status=Order.CANCELLED)
        qs = (qs.annotate(sold=Sum("orderitem__quantity", filter=qualifying))
              .filter(sold__gt=0).order_by("-sold", "-created_at"))
    elif method == "top_rated":
        qs = (qs.annotate(
                average_rating=Avg("reviews__rating", filter=Q(reviews__is_approved=True)),
                review_count=Count("reviews__id", filter=Q(reviews__is_approved=True), distinct=True),
              ).filter(review_count__gt=0)
              .order_by("-average_rating", "-review_count", "-created_at"))
    elif method == "most_discounted":
        qs = (qs.filter(compare_price__gt=F("price"))
              .annotate(discount_rate=ExpressionWrapper(
                  (F("compare_price") - F("price")) * 100.0 / F("compare_price"), output_field=FloatField()))
              .order_by("-discount_rate", "-created_at"))
    elif method == "most_favorited":
        qs = (qs.annotate(favorite_count=Count("favorite_records", distinct=True))
              .filter(favorite_count__gt=0).order_by("-favorite_count", "-created_at"))
    elif method == "manual":
        qs = qs.filter(homepage_sections=section).order_by("homepage_order", "-created_at")
    elif method == "collection":
        if not section.collection_id or not section.collection.is_active:
            return Product.objects.none()
        qs = qs.filter(collections=section.collection).order_by("homepage_order", "-created_at")
    else:
        return Product.objects.none()

    return qs.distinct()[:section.product_limit]


def home(request):
    """Render only the critical first screen; product merchandising loads separately."""
    categories = (Category.objects.filter(is_active=True)
                  .only("name", "slug", "image", "icon_key")
                  .order_by("sort_order", "name"))
    banner_qs = Banner.objects.filter(is_active=True, position="promo")
    # A seasonal campaign banner must not linger after its event. Banner rows
    # are administrator-managed, so ignore old Black Friday copy outside that
    # theme while leaving year-round custom promotions untouched.
    try:
        appearance = SiteAppearance.load()
        active_theme = appearance.active_mode
    except DatabaseError:
        active_theme = "auto"
    if request.user.is_staff:
        preview_theme = request.session.get("melvia_theme_preview")
        if preview_theme:
            active_theme = preview_theme
    from core.themes import automatic_theme, is_black_friday_day
    today = timezone.localdate()
    if active_theme == "auto" or (active_theme == "black_friday" and not is_black_friday_day(today)):
        active_theme = automatic_theme(today)
    if active_theme != "black_friday":
        stale_black_friday = (
            Q(title__icontains="بلک‌فرایدی") | Q(title__icontains="بلک فرایدی") |
            Q(subtitle__icontains="بلک‌فرایدی") | Q(subtitle__icontains="بلک فرایدی") |
            Q(title__icontains="black friday") | Q(subtitle__icontains="black friday")
        )
        banner_qs = banner_qs.exclude(stale_black_friday)
    banners = list(
        banner_qs.only("title", "subtitle", "image", "link", "button_text", "sort_order")
        .order_by("sort_order", "pk")[:8]
    )
    banner = banners[0] if banners else None

    # Resolve promotion URLs from active records; fall back to the catalogue
    # instead of exposing links to missing brand/category pages.
    sheglam_brand = Brand.objects.filter(
        english_name__iexact="SHEGLAM", is_active=True
    ).only("slug", "name", "logo", "english_name").first()
    sheglam_url = (
        reverse("catalog:brand", args=[sheglam_brand.slug])
        if sheglam_brand else reverse("catalog:list")
    )
    tools_category = Category.objects.filter(
        name="ابزار آرایشی", is_active=True
    ).only("slug").first()
    tools_url = tools_category.get_absolute_url() if tools_category else reverse("catalog:list")

    return render(request, "core/home.html", {
        "categories": categories,
        "banner": banner,
        "banners": banners,
        "sheglam_url": sheglam_url,
        "sheglam_brand": sheglam_brand,
        "tools_url": tools_url,
    })


@require_GET
def home_deferred(request):
    """Return non-critical home sections after the initial page has rendered.

    This is a separate request so the hero, service strip, and popular categories
    can be shown first. The response is private because product cards may include
    per-user favourite state and CSRF tokens.
    """
    site_cfg = SiteSettings.load()
    homepage_sections = []
    sections = (HomepageSection.objects.filter(is_active=True)
                .select_related("brand", "category", "collection")
                .prefetch_related("products")
                .order_by("sort_order", "pk"))
    for section in sections:
        if section.section_type == HomepageSection.WHEEL and not site_cfg.wheel_enabled:
            continue
        section_products = _homepage_products(section) if section.selection_method != "none" else []
        if section.section_type == HomepageSection.ABOUT and (section.description or "").strip().startswith("این متن نمونه است"):
            section.description = ""
        homepage_sections.append({"section": section, "products": section_products})

    board_category = Category.objects.filter(name="تابلو", is_active=True).first()
    latest_board_products = (
        Product.objects.filter(status=Product.ACTIVE, category=board_category)
        .select_related("category", "brand").prefetch_related("variants")
        .order_by("-created_at", "-pk")[:6]
        if board_category else Product.objects.none()
    )
    response = render(request, "core/home_deferred.html", {
        "site_cfg": site_cfg,
        "homepage_sections": homepage_sections,
        "board_category": board_category,
        "latest_board_products": latest_board_products,
    })
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def static_page(request, key):
    pages = get_pages(SiteSettings.load())
    page = pages.get(key)
    if not page:
        raise Http404
    return render(request, "core/page.html", {"page": page, "key": key})


def page_not_found(request, exception):
    """Render a clean public 404 page without exposing Django diagnostics."""
    return render(request, "404.html", status=404)


@require_POST
def newsletter(request):
    ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    email = (request.POST.get("email") or "").strip().lower()
    ok, msg = False, ""
    if not hit("newsletter", client_ip(request), 8, 3600):
        msg = "تعداد درخواست‌ها زیاد است؛ کمی بعد دوباره تلاش کنید."
    else:
        try:
            validate_email(email)
        except ValidationError:
            msg = "ایمیل واردشده معتبر نیست."
        else:
            _, created = NewsletterSubscriber.objects.get_or_create(email=email)
            ok = True
            msg = "عضویت شما در خبرنامه ثبت شد." if created else "این ایمیل قبلاً عضو خبرنامه شده است."
    if ajax:
        return JsonResponse({"ok": ok, "message": msg}, status=200 if ok else 400)
    (messages.success if ok else messages.error)(request, msg)
    return redirect(safe_back(request, "/"))


@require_GET
def healthz(request):
    """Minimal readiness endpoint: return no internal details, only DB availability."""
    try:
        connection.ensure_connection()
    except DatabaseError:
        response = HttpResponse("unavailable", status=503, content_type="text/plain; charset=utf-8")
    else:
        response = HttpResponse("ok", content_type="text/plain; charset=utf-8")
    response["Cache-Control"] = "no-store, private"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def robots_txt(request):
    """Keep private/account/checkout routes out of crawlers and publish the sitemap."""
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /dashboard/",
        "Disallow: /django-admin/",
        "Disallow: /accounts/profile/",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /orders/",
        "Disallow: /favorites/",
        "Disallow: /support/track/",
        f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}",
        "",
    ]
    response = HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
