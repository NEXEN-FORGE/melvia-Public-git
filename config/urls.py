from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.static import serve
from django.urls import re_path

from catalog.sitemaps import CategorySitemap, ProductSitemap
from core.sitemaps import StorefrontSitemap

sitemaps = {"storefront": StorefrontSitemap, "products": ProductSitemap, "categories": CategorySitemap}

urlpatterns = [
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("django-admin/", admin.site.urls),
    path("dashboard/", include("dashboard.urls")),
    path("", include("accounts.urls")),
    path("", include("catalog.urls")),
    path("", include("orders.urls")),
    path("", include("support.urls")),
    path("", include("wheel.urls")),
    path("", include("core.urls")),
]
# Uploaded media: served by Django here so small deployments work; use nginx/S3 for heavy traffic.
urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]

# Custom public-facing error page (effective when DEBUG=False).
handler404 = "core.views.page_not_found"
