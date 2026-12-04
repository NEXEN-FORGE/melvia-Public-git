from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from core.testutils import CacheClearMixin, make_category, make_product, make_variant

from .constants import FORBIDDEN_CATEGORY_NAMES
from .models import Category, Product, ProductImage, ProductVariant, Review


class CategoryRulesTests(TestCase):
    def test_forbidden_categories_cannot_be_created(self):
        for name in FORBIDDEN_CATEGORY_NAMES + ["عطر", "عطر و ادکن", "مراقبت  مو"]:
            with self.assertRaises(ValidationError, msg=name):
                Category.objects.create(name=name)

    def test_allowed_category(self):
        category, _ = Category.objects.get_or_create(name="آرایش چشم")
        self.assertEqual(category.slug, "آرایش-چشم")

    def test_makeup_tools_category_keeps_original_bundled_image(self):
        category = Category(name="ابزار آرایشی", icon_key="tools")
        self.assertEqual(category.static_image, "img/cat/tools.webp")

    def test_seed_command_creates_six_allowed_categories(self):
        from django.core.management import call_command
        call_command("seed_initial")
        call_command("seed_initial")  # idempotent
        self.assertEqual(Category.objects.count(), 6)
        self.assertEqual(Category.objects.filter(is_active=True).count(), 6)
        self.assertTrue(Category.objects.filter(name="تابلو", is_active=True).exists())


    def test_seed_command_restores_existing_category_visibility_and_order(self):
        from django.core.management import call_command
        lips, _ = Category.objects.get_or_create(name="آرایش لب")
        lips.slug = "lips"
        lips.icon_key = "old"
        lips.sort_order = 0
        lips.is_active = False
        lips.save()
        call_command("seed_initial")
        lips.refresh_from_db()
        self.assertTrue(lips.is_active)
        self.assertEqual((lips.icon_key, lips.sort_order), ("lips", 1))
        self.assertEqual(
            list(Category.objects.filter(is_active=True).order_by("sort_order", "id").values_list("name", flat=True)),
            ["آرایش لب", "ابزار آرایشی", "مراقبت پوست", "آرایش چشم", "آرایش صورت", "تابلو"],
        )


class ProductTests(CacheClearMixin, TestCase):
    def test_discount_percent_and_slug(self):
        p = make_product(price=80000, compare_price=100000)
        self.assertEqual(p.discount_percent, 20)
        self.assertTrue(p.slug)

    def test_compare_price_must_exceed_price(self):
        p = make_product(price=100, compare_price=50)
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_variant_stock_drives_product_stock(self):
        p = make_product(stock=99)
        make_variant(p, "قرمز", 2)
        make_variant(p, "صورتی", 4, "#FFAAAA")
        p = Product.objects.get(pk=p.pk)
        self.assertEqual(p.total_stock, 6)
        self.assertEqual(p.available_for(None), 0)  # variant must be chosen

    def test_variant_edit_refreshes_product_updated_at(self):
        p = make_product(sku="UPDATED-1")
        old_time = timezone.now() - timedelta(days=3)
        Product.objects.filter(pk=p.pk).update(updated_at=old_time)
        ProductVariant.objects.create(product=p, color_name="رز", finish="shimmer", stock=2)
        p.refresh_from_db()
        self.assertGreater(p.updated_at, old_time)

    def test_list_and_detail_pages(self):
        p = make_product()
        make_variant(p)
        self.assertEqual(self.client.get(reverse("catalog:list")).status_code, 200)
        r = self.client.get(p.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "قرمز")
        self.assertContains(r, 'class="pcard__ph pdp__ph"', html=False)
        self.assertNotContains(r, 'id="pdp-image" src=""', html=False)

    def test_hidden_and_draft_products_not_public(self):
        p = make_product(status=Product.DRAFT)
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("catalog:list")), p.name)

    def test_search_and_discount_filter(self):
        make_product(name="کرم آبرسان", sku="A1", compare_price=200000, price=150000)
        make_product(name="رژ", sku="A2")
        r = self.client.get(reverse("catalog:list") + "?discounted=1")
        self.assertContains(r, "کرم آبرسان")
        self.assertNotContains(r, "رژ لب")
        self.assertContains(self.client.get(reverse("catalog:list") + "?q=آبرسان"), "کرم آبرسان")

    def test_short_category_route_and_ajax_sort_fragment(self):
        category = make_category("آرایش لب", "lips")
        product = make_product(name="رژ لب کوتاه", sku="SHORT-CAT", category=category)
        short_url = category.get_absolute_url()
        self.assertEqual(short_url, "/shop/lip-makeup/")
        normal = self.client.get(short_url)
        self.assertEqual(normal.status_code, 200)
        self.assertContains(normal, product.name)
        self.assertContains(normal, 'rel="canonical"', html=False)

        fragment = self.client.get(
            short_url + "?sort=cheap",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_ACCEPT="text/html",
        )
        self.assertEqual(fragment.status_code, 200)
        self.assertContains(fragment, "data-catalog-content")
        self.assertContains(fragment, product.name)
        self.assertNotContains(fragment, "<!doctype html>")

    def test_legacy_category_query_redirects_to_short_shareable_url(self):
        category = make_category("آرایش لب", "lips")
        response = self.client.get(reverse("catalog:list") + "?category=%D8%A2%D8%B1%D8%A7%DB%8C%D8%B4-%D9%84%D8%A8&sort=cheap")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], category.get_absolute_url() + "?sort=cheap")

    def test_favorites_require_login_and_toggle_per_account(self):
        p = make_product()
        url = reverse("catalog:toggle_favorite", args=[p.pk])
        guest_response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(guest_response.status_code, 302)
        self.assertRedirects(guest_response, reverse("accounts:login") + "?next=" + url)
        self.assertEqual(self.client.get(reverse("catalog:favorites")).status_code, 302)

        user = get_user_model().objects.create_user(username="09123456789", password="test-pass-123")
        self.client.force_login(user)
        r = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r.json()["active"])
        self.assertContains(self.client.get(reverse("catalog:favorites")), p.name)
        r = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(r.json()["active"])


# ---------------------------------------------------------------- WebP conversion of uploads
import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image


def png_upload(name="photo.png", size=(2000, 1000), mode="RGB", color=(200, 50, 50)):
    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class WebPUploadTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.tmp)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)
        super().tearDown()

    def test_product_image_is_converted_and_resized(self):
        p = make_product(image=png_upload())
        self.assertTrue(p.image.name.endswith(".webp"), p.image.name)
        with Image.open(p.image.path) as im:
            self.assertEqual(im.format, "WEBP")
            self.assertEqual(max(im.size), 1400)

    def test_variant_finish_and_gallery_images_render_with_lazy_thumbnails(self):
        p = make_product(sku="GALLERY-1")
        ProductVariant.objects.create(
            product=p, color_name="رز شاین", hex_color="#D58AA6", finish="shimmer", stock=4,
        )
        ProductImage.objects.create(
            product=p, image=png_upload("detail.png", (500, 500)),
            caption="نمای نزدیک", alt_text="نمای نزدیک رژ لب",
        )
        response = self.client.get(p.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "شاین‌دار")
        self.assertContains(response, "نمای نزدیک")
        self.assertContains(response, 'loading="lazy"')
        self.assertContains(response, "آخرین به‌روزرسانی")

    def test_variant_and_category_images_converted(self):
        p = make_product(sku="W2")
        v = ProductVariant.objects.create(product=p, color_name="رز", hex_color="#B76E79", stock=1, image=png_upload("c.png"))
        self.assertTrue(v.image.name.endswith(".webp"))
        c, _ = Category.objects.get_or_create(name="آرایش چشم")
        c.image = png_upload("cat.png")
        c.save()
        with Image.open(c.image.path) as im:
            self.assertEqual((im.format, max(im.size)), ("WEBP", 600))

    def test_transparency_is_kept(self):
        p = make_product(sku="W3", image=png_upload("t.png", (100, 100), "RGBA", (255, 0, 0, 0)))
        with Image.open(p.image.path) as im:
            self.assertEqual(im.mode, "RGBA")

    def test_resaving_does_not_reconvert_or_rename(self):
        p = make_product(sku="W4", image=png_upload())
        name = p.image.name
        p.name = "نام جدید"
        p.save()
        p.refresh_from_db()
        self.assertEqual(p.image.name, name)

    def test_panel_upload_is_converted(self):
        boss = get_user_model().objects.create_superuser("boss", password="pw-12345-xyz")
        self.client.force_login(boss)
        cat = make_category()
        r = self.client.post(reverse("dashboard:product_create"), {
            "name": "پالت", "slug": "", "sku": "PAL-9", "category": cat.pk, "description": "", "price": 90000, "compare_price": "",
            "stock": 3, "status": "active", "image": png_upload("palette.png"),
            "variants-TOTAL_FORMS": 0, "variants-INITIAL_FORMS": 0, "variants-MIN_NUM_FORMS": 0, "variants-MAX_NUM_FORMS": 30,
            "gallery_images-TOTAL_FORMS": 0, "gallery_images-INITIAL_FORMS": 0,
            "gallery_images-MIN_NUM_FORMS": 0, "gallery_images-MAX_NUM_FORMS": 30,
        })
        self.assertRedirects(r, reverse("dashboard:product_list"))
        self.assertTrue(Product.objects.get(sku="PAL-9").image.name.endswith(".webp"))

    def test_unreadable_image_is_not_silently_saved_in_its_original_format(self):
        invalid = SimpleUploadedFile("broken.png", b"not-an-image", content_type="image/png")
        with self.assertRaises(ValidationError):
            make_product(sku="BROKEN-IMAGE", image=invalid)
        self.assertFalse(Product.objects.filter(sku="BROKEN-IMAGE").exists())

    def test_non_image_upload_is_rejected_by_form(self):
        boss = get_user_model().objects.create_superuser("boss", password="pw-12345-xyz")
        self.client.force_login(boss)
        r = self.client.post(reverse("dashboard:product_create"), {
            "name": "x", "slug": "", "sku": "BAD-1", "category": make_category().pk, "price": 1, "stock": 1, "status": "active",
            "image": SimpleUploadedFile("evil.png", b"not an image", content_type="image/png"),
            "variants-TOTAL_FORMS": 0, "variants-INITIAL_FORMS": 0, "variants-MIN_NUM_FORMS": 0, "variants-MAX_NUM_FORMS": 30,
            "gallery_images-TOTAL_FORMS": 0, "gallery_images-INITIAL_FORMS": 0,
            "gallery_images-MIN_NUM_FORMS": 0, "gallery_images-MAX_NUM_FORMS": 30,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Product.objects.filter(sku="BAD-1").exists())


class ReviewOutputSecurityTests(CacheClearMixin, TestCase):
    def test_review_html_is_escaped_in_public_product_page(self):
        product = make_product()
        user = get_user_model().objects.create_user(username="reviewer", password="test-pass-123")
        Review.objects.create(
            product=product,
            user=user,
            rating=5,
            text='<script>alert("x")</script><img src=x onerror=alert(1)>',
            is_approved=True,
        )

        response = self.client.get(product.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;')
        self.assertContains(response, '&lt;img src=x onerror=alert(1)&gt;')
        self.assertNotContains(response, '<script>alert("x")</script>')
