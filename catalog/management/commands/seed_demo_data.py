"""Create clearly fictional products for a local portfolio/demo instance."""
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from catalog.constants import INITIAL_CATEGORIES
from catalog.models import Brand, Category, Product
from core.models import HomepageSection


DEMO_PRODUCTS = [
    {
        "sku": "DEMO-MELVIA-LIP-001",
        "slug": "demo-velvet-lipstick",
        "name": "رژ لب مخملی (نمونه نمایشی)",
        "category_name": "آرایش لب",
        "icon_key": "lips",
        "price": 420000,
        "compare_price": 520000,
        "stock": 12,
        "image": "lipstick.webp",
        "description": "این محصول صرفاً برای نمایش امکانات فروشگاه ساخته شده و کالای واقعی برای خرید نیست.",
        "homepage_order": 1,
    },
    {
        "sku": "DEMO-MELVIA-EYE-002",
        "slug": "demo-eye-palette",
        "name": "پالت سایه چشم (نمونه نمایشی)",
        "category_name": "آرایش چشم",
        "icon_key": "eyes",
        "price": 680000,
        "compare_price": 790000,
        "stock": 8,
        "image": "palette.webp",
        "description": "اطلاعات، قیمت و موجودی این محصول ساختگی و مخصوص نسخه نمایشی است.",
        "homepage_order": 2,
    },
    {
        "sku": "DEMO-MELVIA-SKIN-003",
        "slug": "demo-hydrating-cream",
        "name": "کرم آبرسان (نمونه نمایشی)",
        "category_name": "مراقبت پوست",
        "icon_key": "skin",
        "price": 350000,
        "compare_price": 410000,
        "stock": 15,
        "image": "cream.webp",
        "description": "تصویر این کالا از فایل هنری محلی پروژه استفاده می‌کند؛ مشخصات آن نمونه است.",
        "homepage_order": 3,
    },
]


class Command(BaseCommand):
    help = "Add fictional products and images for a local MELVIA portfolio/demo instance."

    def handle(self, *args, **options):
        category_map = {}
        for order, (name, icon_key) in enumerate(INITIAL_CATEGORIES, start=1):
            category, _ = Category.objects.get_or_create(
                name=name,
                defaults={"icon_key": icon_key, "sort_order": order, "is_active": True},
            )
            category_map[name] = category

        brand, _ = Brand.objects.get_or_create(
            slug="melvia-demo",
            defaults={
                "name": "ملویا استودیو (نمونه)",
                "english_name": "MELVIA DEMO",
                "description": "برند و اطلاعات این بخش صرفاً برای نمایش محلی ساخته شده‌اند.",
                "is_active": True,
            },
        )

        products = []
        image_dir = Path(settings.BASE_DIR) / "static" / "img" / "prod"
        for data in DEMO_PRODUCTS:
            fields = dict(data)
            image_name = fields.pop("image")
            category = category_map[fields.pop("category_name")]
            fields.pop("icon_key", None)
            product, created = Product.objects.get_or_create(
                sku=fields["sku"],
                defaults={
                    **fields,
                    "category": category,
                    "brand": brand,
                    "status": Product.ACTIVE,
                    "is_featured": True,
                },
            )
            if not created:
                for key, value in fields.items():
                    setattr(product, key, value)
                product.category = category
                product.brand = brand
                product.status = Product.ACTIVE
                product.is_featured = True
                product.save()

            if not product.image:
                image_path = image_dir / image_name
                if image_path.is_file():
                    with image_path.open("rb") as source:
                        product.image.save(image_name, File(source), save=True)
                else:
                    self.stdout.write(self.style.WARNING(f"image not found: {image_path}"))

            products.append(product)
            label = "created" if created else "updated"
            self.stdout.write(f"{label}: {product.name} [{product.sku}]")

        # Only the demo Picks shelf is populated. Sales, reviews and favourites
        # are intentionally not fabricated for the other data-driven shelves.
        picks = HomepageSection.objects.filter(section_type=HomepageSection.PICKS).first()
        if picks:
            picks.selection_method = "manual"
            picks.is_active = True
            picks.title = "منتخب‌های نمایشی ملویا"
            picks.description = "این محصولات ساختگی هستند و فقط برای نمایش امکانات نسخه دمو استفاده می‌شوند."
            picks.save()
            picks.products.set(products)

        self.stdout.write(self.style.SUCCESS(
            "Demo catalogue ready. All listed names, prices, stock and product details are fictional."
        ))
