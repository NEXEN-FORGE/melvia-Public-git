from django.urls import path
from core.temporal import coarse_time_since

from catalog.models import Brand, Category, Product, ProductCollection
from core.models import Banner, HomepageSection
from orders.models import Coupon
from wheel.models import Prize

from . import views
from .crud import Crud
from .forms import (BannerForm, BrandForm, CategoryForm, CouponForm, HomepageSectionForm,
                    ProductCollectionForm, PrizeForm, ProductForm, ProductImageFormSet, VariantFormSet)
from .decorators import staff_required

app_name = "dashboard"

def num(v):
    s = f"{v:f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


CRUDS = [
    Crud("product", Product, ProductForm, "محصولات",
         [("نام", "name"), ("SKU", "sku"), ("برند", "brand"), ("دسته", "category"), ("قیمت", "price"), ("موجودی", "total_stock"),
          ("وضعیت", "get_status_display"), ("ویژه", "is_featured"),
          ("آخرین ویرایش", lambda p: coarse_time_since(p.updated_at))],
         search_fields=("name", "sku"), formset_class=VariantFormSet,
         extra_formsets=(("gallery", "تصاویر گالری محصول (حداکثر ۳۰ تصویر)", ProductImageFormSet),),
         select_related=("category", "brand")),
    Crud("brand", Brand, BrandForm, "برندها",
         [("نام", "name"), ("نام انگلیسی", "english_name"), ("تعداد محصول", lambda b: b.products.count()), ("فعال", "is_active")],
         search_fields=("name", "english_name", "slug")),
    Crud("collection", ProductCollection, ProductCollectionForm, "مجموعه محصولات",
         [("نام مجموعه", "name"), ("تعداد محصول", lambda c: c.products.count()), ("فعال", "is_active")],
         search_fields=("name", "slug")),
    Crud("home_section", HomepageSection, HomepageSectionForm, "بخش‌های صفحه اصلی",
         [("عنوان", "title"), ("نوع بخش", "get_section_type_display"), ("روش انتخاب", "get_selection_method_display"),
          ("تعداد", "product_limit"), ("ترتیب", "sort_order"), ("نمایش", "is_active")],
         search_fields=("title",), select_related=("brand", "category", "collection")),
    Crud("category", Category, CategoryForm, "دسته‌بندی‌ها",
         [("نام", "name"), ("ترتیب", "sort_order"), ("فعال", "is_active")], search_fields=("name",)),
    Crud("coupon", Coupon, CouponForm, "کدهای تخفیف",
         [("کد", "code"), ("نوع", "get_type_display"), ("مقدار", lambda c: num(c.value)), ("حداقل سفارش", "min_order"),
          ("استفاده", lambda c: f"{c.used_count}/{c.max_uses or '∞'}"), ("انقضا", lambda c: c.expires_at.strftime("%Y-%m-%d") if c.expires_at else ""),
          ("منبع", lambda c: "گردونه" if c.source == "wheel" else "مدیر"), ("فعال", "is_active")],
         search_fields=("code",)),
    Crud("prize", Prize, PrizeForm, "جوایز گردونه",
         [("عنوان", "label"), ("نوع", "get_kind_display"), ("مقدار", lambda p: num(p.value)), ("وزن", "weight"), ("فعال", "is_active")]),
    Crud("banner", Banner, BannerForm, "بنرهای صفحه اصلی",
         [("عنوان", "title"), ("لینک", "link"), ("ترتیب", "sort_order"), ("فعال", "is_active")]),
]

urlpatterns = [
    path("", views.home, name="home"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/action/", views.order_action, name="order_action"),
    path("inventory/", views.inventory, name="inventory"),
    path("tickets/", views.ticket_list, name="ticket_list"),
    path("tickets/<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("reviews/", views.review_list, name="review_list"),
    path("newsletter/", views.newsletter_list, name="newsletter_list"),
    path("newsletter/export/", views.newsletter_export, name="newsletter_export"),
    path("customers/", views.customer_list, name="customer_list"),
    path("wheel-spins/", views.wheel_spins, name="wheel_spins"),
    path("reports/", views.reports, name="reports"),
    path("settings/<str:section>/", views.settings_view, name="settings"),
    path("appearance/", views.appearance_view, name="appearance"),
    path("integrations/", views.integrations_view, name="integrations"),
    path("backups/latest/", views.backup_latest_download, name="backup_latest_download"),
    path("integrations/mediana/test/", views.test_mediana_connection_view, name="mediana_test"),
    path("pos/", views.pos, name="pos"),
    path("pos/receipt/<int:pk>/", views.receipt, name="receipt"),
]
for crud in CRUDS:
    urlpatterns += crud.urls()
