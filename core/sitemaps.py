from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from catalog.models import Product


class StorefrontSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return ("home", "shop", "about", "guide", "shipping", "returns", "faq", "terms", "privacy", "contact")

    def location(self, item):
        if item == "home":
            return reverse("core:home")
        if item == "shop":
            return reverse("catalog:list")
        return reverse("core:page", args=[item])


class ProductSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Product.objects.filter(status=Product.ACTIVE).order_by("-updated_at", "-pk")

    def lastmod(self, item):
        return item.updated_at
