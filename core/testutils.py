from django.core.cache import cache

from catalog.models import Category, Product, ProductVariant


def make_category(name="آرایش لب", key="lips"):
    return Category.objects.get_or_create(name=name, defaults={"icon_key": key})[0]


def make_product(name="رژ لب مات", sku="LIP-1", price=140000, stock=5, **kw):
    kw.setdefault("status", Product.ACTIVE)
    return Product.objects.create(name=name, sku=sku, price=price, stock=stock, category=kw.pop("category", None) or make_category(), **kw)


def make_variant(product, color="قرمز", stock=3, hex_color="#B00020"):
    return ProductVariant.objects.create(product=product, color_name=color, hex_color=hex_color, stock=stock)


class CacheClearMixin:
    def setUp(self):
        cache.clear()
        super().setUp()
