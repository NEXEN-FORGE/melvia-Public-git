"""Product sitemap entries for the public storefront."""
from django.contrib.sitemaps import Sitemap

from .models import Category, Product


class ProductSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Product.objects.filter(status=Product.ACTIVE).order_by("-updated_at", "-pk")

    def lastmod(self, item):
        return item.updated_at


class CategorySitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.65

    def items(self):
        return Category.objects.filter(is_active=True).order_by("sort_order", "pk")
