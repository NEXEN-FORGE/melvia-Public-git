import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Prefetch, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.utils import safe_back
from core.ratelimit import client_ip, hit
from orders.models import OrderItem

from .forms import ReviewForm
from .models import Brand, Category, Product, ProductFavorite, ProductImage, Review, CATEGORY_PUBLIC_KEYS

SORTS = {
    "new": ("-created_at", "جدیدترین"),
    "cheap": ("price", "ارزان‌ترین"),
    "expensive": ("-price", "گران‌ترین"),
    "popular": ("-sold", "پرفروش‌ترین"),
    "rating": ("-average_rating", "ترندها (امتیاز مشتریان)"),
    "discount": ("-discount_rate", "بیشترین تخفیف"),
    "most_liked": ("-favorite_count", "محبوب‌ترین‌ها بر اساس علاقه‌مندی"),
}


def _category_for_public_key(category_slug):
    """Resolve short English category keys and legacy database slugs."""
    icon_key = next((icon for icon, public_key in CATEGORY_PUBLIC_KEYS.items()
                     if public_key == category_slug), None)
    lookup = Q(slug=category_slug)
    if icon_key:
        lookup |= Q(icon_key=icon_key)
    return get_object_or_404(Category.objects.filter(is_active=True).filter(lookup))


def _render_catalog(request, context):
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if is_ajax:
        # A small per-IP budget prevents rapid filter hammering. The site-wide
        # middleware and Runflare/Cloudflare edge limits remain the outer layers.
        if not hit("catalog-filter", client_ip(request), 60, 60):
            response = HttpResponse("تعداد درخواست‌های فیلتر زیاد است؛ کمی بعد دوباره تلاش کنید.", status=429)
            response["Retry-After"] = "60"
            response["Cache-Control"] = "no-store, private"
            return response
        response = render(request, "catalog/partials/listing.html", context)
    else:
        response = render(request, "catalog/list.html", context)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store, max-age=0"
    return response


def _catalog_context(request, *, page, category=None, brand=None, q="", sort="new", discounted=False):
    params = request.GET.copy()
    params.pop("page", None)
    params.pop("category", None)
    querystring = params.urlencode()
    listing_url = request.path
    all_url = "/products/"
    title = (brand.name if brand else category.name if category else
             "محصولات تخفیف‌دار" if discounted else "نتایج جستجو" if q else "فروشگاه")
    sheglam_brand = Brand.objects.filter(english_name__iexact="SHEGLAM", is_active=True).only("slug").first()
    sheglam_url = f"/brands/{sheglam_brand.slug}/" if sheglam_brand else "/products/"
    return {
        "page": page, "category": category, "q": q, "sort": sort, "sorts": SORTS,
        "categories": Category.objects.filter(is_active=True), "querystring": querystring,
        "discounted": discounted, "brand": brand, "sheglam_url": sheglam_url,
        "listing_url": listing_url, "all_url": all_url,
        "page_title": f"{title} | ملویا",
        "brand_description": (
            brand.description if brand and not (brand.description or "").strip().startswith("برند نمونه") else ""
        ),
        "canonical_url": request.build_absolute_uri(request.path),
    }


def product_list(request, category_slug=None):
    qs = Product.objects.filter(status=Product.ACTIVE).select_related("category", "brand").prefetch_related("variants")
    category = None
    legacy_category = (request.GET.get("category") or "").strip()
    if category_slug:
        category = _category_for_public_key(category_slug)
        qs = qs.filter(category=category)
    elif legacy_category:
        category = _category_for_public_key(legacy_category)
        # Old /products/?category=... links become clean, permanent category URLs.
        params = request.GET.copy()
        params.pop("category", None)
        suffix = f"?{params.urlencode()}" if params else ""
        return redirect(category.get_absolute_url() + suffix, permanent=True)

    brand = None
    brand_slug = (request.GET.get("brand") or "").strip()
    if brand_slug:
        brand = get_object_or_404(Brand, slug=brand_slug, is_active=True)
        qs = qs.filter(brand=brand)
    q = (request.GET.get("q") or "").strip()[:100]
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(sku__iexact=q))
    sort = request.GET.get("sort", "new")
    discounted = request.GET.get("discounted") in ("1", "true", "on") or sort == "discount"
    if discounted:
        qs = qs.filter(compare_price__gt=F("price"))
    if sort == "discount":
        qs = qs.annotate(discount_rate=ExpressionWrapper(
            (F("compare_price") - F("price")) * 100.0 / F("compare_price"), output_field=FloatField()
        )).order_by("-discount_rate", "-created_at")
    elif sort == "popular":
        sales_filter = (Q(orderitem__order__is_paid=True) | Q(orderitem__order__status="delivered")) & ~Q(orderitem__order__status="cancelled")
        qs = qs.annotate(sold=Sum("orderitem__quantity", filter=sales_filter)).order_by("-sold", "-created_at")
    elif sort == "most_liked":
        qs = qs.annotate(favorite_count=Count("favorite_records", distinct=True)).filter(favorite_count__gt=0).order_by("-favorite_count", "-created_at")
    elif sort == "rating":
        qs = qs.annotate(average_rating=Avg("reviews__rating", filter=Q(reviews__is_approved=True)),
                         review_count=Count("reviews__id", filter=Q(reviews__is_approved=True), distinct=True)).filter(review_count__gt=0).order_by("-average_rating", "-review_count", "-created_at")
    else:
        sort = sort if sort in SORTS else "new"
        qs = qs.order_by(SORTS[sort][0])
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    context = _catalog_context(request, page=page, category=category, brand=brand, q=q, sort=sort, discounted=discounted)
    return _render_catalog(request, context)


def category_list(request, category_slug):
    return product_list(request, category_slug=category_slug)


def brand_detail(request, slug):
    brand = get_object_or_404(Brand, slug=slug, is_active=True)
    qs = Product.objects.filter(status=Product.ACTIVE, brand=brand).select_related("category", "brand").prefetch_related("variants")
    sort = request.GET.get("sort", "new")
    if sort == "discount":
        qs = qs.filter(compare_price__gt=F("price")).annotate(discount_rate=ExpressionWrapper(
            (F("compare_price") - F("price")) * 100.0 / F("compare_price"), output_field=FloatField()
        )).order_by("-discount_rate", "-created_at")
    elif sort == "popular":
        sales_filter = (Q(orderitem__order__is_paid=True) | Q(orderitem__order__status="delivered")) & ~Q(orderitem__order__status="cancelled")
        qs = qs.annotate(sold=Sum("orderitem__quantity", filter=sales_filter)).order_by("-sold", "-created_at")
    elif sort == "most_liked":
        qs = qs.annotate(favorite_count=Count("favorite_records", distinct=True)).filter(favorite_count__gt=0).order_by("-favorite_count", "-created_at")
    elif sort == "rating":
        qs = qs.annotate(average_rating=Avg("reviews__rating", filter=Q(reviews__is_approved=True)),
                         review_count=Count("reviews__id", filter=Q(reviews__is_approved=True), distinct=True)).filter(review_count__gt=0).order_by("-average_rating", "-review_count", "-created_at")
    else:
        sort = sort if sort in SORTS else "new"
        qs = qs.order_by(SORTS[sort][0])
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    context = _catalog_context(request, page=page, category=None, brand=brand, q="", sort=sort, discounted=sort == "discount")
    return _render_catalog(request, context)


def can_review(user, product) -> bool:
    if not user.is_authenticated:
        return False
    return OrderItem.objects.filter(order__user=user, order__status="delivered", product=product).exists()


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category", "brand").prefetch_related(
            "variants",
            Prefetch("gallery_images", queryset=ProductImage.objects.filter(is_active=True)),
        ),
        slug=slug, status=Product.ACTIVE)
    variants = product.active_variants
    gallery_images = product.gallery_images.all()
    primary_image = product.image.url if product.image else ""
    if not primary_image:
        primary_image = next((photo.image.url for photo in gallery_images if photo.image), "")
    if not primary_image:
        primary_image = next((variant.display_image for variant in variants if variant.display_image), "")
    variant_data = [
        {"id": v.id, "name": v.color_name, "hex": v.hex_color, "finish": v.get_finish_display(),
         "image": v.display_image, "stock": v.stock}
        for v in variants
    ]
    # Product cards access brand/category and variant stock; prefetch these to
    # avoid one or more extra database queries for each related product.
    related = (Product.objects.filter(status=Product.ACTIVE, category=product.category)
               .exclude(pk=product.pk).select_related("category", "brand")
               .prefetch_related("variants").order_by("-created_at", "-pk")[:4])
    reviews = product.reviews.filter(is_approved=True).select_related("user")
    user_review = None
    if request.user.is_authenticated:
        user_review = Review.objects.filter(product=product, user=request.user).first()
    allowed = can_review(request.user, product) and user_review is None
    return render(request, "catalog/detail.html", {
        "product": product, "variants": variants, "variant_json": variant_data,
        "gallery_images": gallery_images, "primary_image": primary_image, "related": related,
        "reviews": reviews, "user_review": user_review, "can_review": allowed, "review_form": ReviewForm(),
    })


@login_required
@require_POST
def submit_review(request, slug):
    product = get_object_or_404(Product, slug=slug, status=Product.ACTIVE)
    if not can_review(request.user, product):
        messages.error(request, "فقط مشتریانی که این محصول را دریافت کرده‌اند می‌توانند نظر ثبت کنند.")
        return redirect(product)
    if Review.objects.filter(product=product, user=request.user).exists():
        messages.info(request, "شما قبلاً برای این محصول نظر ثبت کرده‌اید.")
        return redirect(product)
    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.product, review.user = product, request.user
        review.save()
        messages.success(request, "نظر شما ثبت شد و پس از تأیید مدیر نمایش داده می‌شود.")
    else:
        messages.error(request, "نظر ثبت نشد؛ فرم را بررسی کنید.")
    return redirect(product)


@login_required
@require_POST
def toggle_favorite(request, pk):
    product = get_object_or_404(Product, pk=pk, status=Product.ACTIVE)
    # Likes belong to a signed-in account and stay consistent across devices.
    visitor_key = f"user:{request.user.pk}"
    legacy_key = request.session.pop("favorite_visitor_key", "")
    if legacy_key:
        legacy_ids = ProductFavorite.objects.filter(visitor_key=legacy_key).values_list("product_id", flat=True)
        for old_id in legacy_ids:
            ProductFavorite.objects.get_or_create(product_id=old_id, visitor_key=visitor_key)
        ProductFavorite.objects.filter(visitor_key=legacy_key).delete()

    existing = ProductFavorite.objects.filter(product=product, visitor_key=visitor_key).first()
    if existing:
        existing.delete()
        active = False
    else:
        ProductFavorite.objects.get_or_create(product=product, visitor_key=visitor_key)
        active = True

    favs = list(ProductFavorite.objects.filter(visitor_key=visitor_key).values_list("product_id", flat=True))
    request.session["favorites"] = sorted(favs)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "active": active})
    return redirect(safe_back(request, "/"))


@login_required
def favorites(request):
    products = Product.objects.filter(
        favorite_records__visitor_key=f"user:{request.user.pk}", status=Product.ACTIVE
    ).select_related("category", "brand").prefetch_related("variants").distinct()
    return render(request, "catalog/favorites.html", {"products": products})
