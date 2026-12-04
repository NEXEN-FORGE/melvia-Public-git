import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Product, StockMovement
from core.testutils import CacheClearMixin, make_category, make_product
from core.models import SiteAppearance
from orders.models import Coupon, Order
from orders.services import create_order

User = get_user_model()
CUSTOMER = {"full_name": "سارا", "phone": "09123456789", "province": "تهران", "city": "تهران", "address": "x", "payment_method": "cod"}

STAFF_URLS = ["dashboard:home", "dashboard:order_list", "dashboard:inventory", "dashboard:ticket_list", "dashboard:review_list",
              "dashboard:newsletter_list", "dashboard:newsletter_export", "dashboard:customer_list", "dashboard:wheel_spins",
              "dashboard:reports", "dashboard:pos", "dashboard:product_list", "dashboard:product_create", "dashboard:category_list",
              "dashboard:category_create", "dashboard:brand_list", "dashboard:brand_create",
              "dashboard:collection_list", "dashboard:collection_create", "dashboard:home_section_list",
              "dashboard:home_section_create", "dashboard:coupon_list", "dashboard:coupon_create", "dashboard:prize_list",
              "dashboard:prize_create", "dashboard:banner_list", "dashboard:banner_create"]


class PermissionTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.customer = User.objects.create_user("09123456789", password="pw-12345-xyz")
        self.staff = User.objects.create_user("staff", password="pw-12345-xyz", is_staff=True)
        self.boss = User.objects.create_superuser("boss", password="pw-12345-xyz")

    def test_anonymous_redirected_to_login(self):
        for name in STAFF_URLS:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn(reverse("accounts:login"), r["Location"], name)

    def test_customer_forbidden(self):
        self.client.force_login(self.customer)
        for name in STAFF_URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_staff_can_open_all_pages(self):
        self.client.force_login(self.staff)
        for name in STAFF_URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_settings_superuser_only(self):
        for section in ("shipping", "popup", "general"):
            url = reverse("dashboard:settings", args=[section])
            self.client.force_login(self.staff)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.client.force_login(self.boss)
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_integrations_page_is_superuser_only_and_loads_without_api_keys(self):
        url = reverse("dashboard:integrations")
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.boss)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Google reCAPTCHA")
        self.assertContains(response, "درگاه پرداخت زرین‌پال")
        self.assertContains(response, "اینماد")

    def test_superuser_shortcut_only_shows_for_superuser_and_opens_own_account(self):
        self.client.force_login(self.boss)
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "SUPER USER")
        self.assertContains(response, reverse("admin:auth_user_change", args=[self.boss.pk]))

        self.client.force_login(self.staff)
        response = self.client.get(reverse("dashboard:home"))
        self.assertNotContains(response, "SUPER USER")

    def test_post_endpoints_forbidden_for_customer(self):
        p = make_product()
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(reverse("dashboard:product_delete", args=[p.pk])).status_code, 403)
        self.assertTrue(Product.objects.filter(pk=p.pk).exists())

    def test_delete_requires_post(self):
        p = make_product()
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("dashboard:product_delete", args=[p.pk])).status_code, 405)


class DashboardActionTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        self.boss = User.objects.create_superuser("boss", password="pw-12345-xyz")
        self.client.force_login(self.boss)

    def test_dashboard_numbers_are_real(self):
        p = make_product(stock=2)
        create_order(items=[{"product_id": p.id, "variant_id": None, "qty": 1}], customer=CUSTOMER)
        r = self.client.get(reverse("dashboard:home"))
        self.assertEqual((r.context["total_orders"], r.context["new_orders"], r.context["total_products"]), (1, 1, 1))
        self.assertEqual(r.context["draft_products"], 6)
        self.assertEqual(r.context["today_sales"], Order.objects.get().total)
        self.assertEqual(r.context["low_stock_count"], 1)  # stock 1 <= threshold 5

    def test_empty_dashboard_has_zeroes(self):
        r = self.client.get(reverse("dashboard:home"))
        self.assertEqual((r.context["total_orders"], r.context["today_sales"]), (0, 0))

    def test_order_status_change_via_panel(self):
        p = make_product(stock=2)
        o = create_order(items=[{"product_id": p.id, "variant_id": None, "qty": 2}], customer=CUSTOMER)
        self.client.post(reverse("dashboard:order_action", args=[o.pk]), {"action": "status", "status": "cancelled"})
        o.refresh_from_db(); p.refresh_from_db()
        self.assertEqual((o.status, p.stock), ("cancelled", 2))
        self.client.post(reverse("dashboard:order_action", args=[o.pk]), {"action": "shipping", "carrier": "پست", "shipping_tracking_code": "123"})
        o.refresh_from_db()
        self.assertEqual(o.shipping_tracking_code, "123")

    def test_pos_sale_decreases_stock_and_logs_movement(self):
        p = make_product(stock=5, price=100000)
        items = json.dumps([{"product": p.id, "variant": None, "qty": 2}])
        r = self.client.post(reverse("dashboard:pos"), {"items_json": items, "payment_method": "pos_cash", "full_name": "", "phone": ""})
        o = Order.objects.get()
        self.assertRedirects(r, reverse("dashboard:receipt", args=[o.pk]))
        self.assertEqual((o.channel, o.status, o.total, o.is_paid), ("pos", "delivered", 200000, True))
        p.refresh_from_db()
        self.assertEqual(p.stock, 3)
        m = StockMovement.objects.get()
        self.assertEqual((m.delta, m.reason, m.reference, m.created_by_id), (-2, "pos", o.tracking_code, self.boss.id))
        self.assertContains(self.client.get(reverse("dashboard:receipt", args=[o.pk])), o.tracking_code)

    def test_pos_cannot_oversell(self):
        p = make_product(stock=1)
        items = json.dumps([{"product": p.id, "variant": None, "qty": 2}])
        self.client.post(reverse("dashboard:pos"), {"items_json": items, "payment_method": "pos_cash"})
        self.assertFalse(Order.objects.exists())
        p.refresh_from_db()
        self.assertEqual(p.stock, 1)

    def test_manual_inventory_adjustment(self):
        p = make_product(stock=2)
        self.client.post(reverse("dashboard:inventory"), {"target": f"p:{p.id}", "delta": 5, "note": "ورود کالا"})
        p.refresh_from_db()
        self.assertEqual(p.stock, 7)
        self.client.post(reverse("dashboard:inventory"), {"target": f"p:{p.id}", "delta": -50})
        p.refresh_from_db()
        self.assertEqual(p.stock, 7)  # cannot go negative
        self.assertEqual(StockMovement.objects.filter(reason="manual").count(), 1)

    def test_shipping_settings_change_checkout_math(self):
        self.client.post(reverse("dashboard:settings", args=["shipping"]),
                         {"shipping_fee": 70000, "free_shipping_threshold": 0, "inventory_policy": "placed", "low_stock_threshold": 5})
        from orders.pricing import compute_quote
        self.assertEqual(compute_quote(10_000_000, None).shipping_fee, 70000)

    def test_create_product_with_variant_through_panel(self):
        cat = make_category()
        r = self.client.post(reverse("dashboard:product_create"), {
            "name": "پالت", "slug": "", "sku": "PAL-1", "category": cat.pk, "description": "", "price": 90000, "compare_price": "",
            "stock": 0, "status": "active",
            "variants-TOTAL_FORMS": 2, "variants-INITIAL_FORMS": 0, "variants-MIN_NUM_FORMS": 0, "variants-MAX_NUM_FORMS": 30,
            "variants-0-color_name": "رز", "variants-0-hex_color": "#B76E79", "variants-0-finish": "shimmer", "variants-0-stock": 4, "variants-0-is_active": "on",
            "variants-1-color_name": "", "variants-1-hex_color": "#C69A68", "variants-1-finish": "standard", "variants-1-stock": 0, "variants-1-is_active": "on",
            "gallery_images-TOTAL_FORMS": 0, "gallery_images-INITIAL_FORMS": 0,
            "gallery_images-MIN_NUM_FORMS": 0, "gallery_images-MAX_NUM_FORMS": 30,
        })
        self.assertRedirects(r, reverse("dashboard:product_list"))
        p = Product.objects.get(sku="PAL-1")
        self.assertEqual(p.variants.count(), 1)
        self.assertEqual(p.variants.get().finish, "shimmer")
        self.assertEqual(p.total_stock, 4)

    def test_forbidden_category_rejected_in_panel(self):
        r = self.client.post(reverse("dashboard:category_create"), {"name": "مراقبت مو", "slug": "", "icon_key": "", "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 200)
        from catalog.models import Category
        self.assertFalse(Category.objects.filter(name__icontains="مراقبت مو").exists())
        self.assertTrue(Category.objects.filter(name="آرایش لب").exists())

    def test_coupon_crud_validation(self):
        r = self.client.post(reverse("dashboard:coupon_create"), {"code": "bad", "type": "percent", "value": 150, "min_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Coupon.objects.exists())
        self.client.post(reverse("dashboard:coupon_create"), {"code": "ok1", "type": "percent", "value": 15, "min_order": 0, "is_active": "on"})
        self.assertTrue(Coupon.objects.filter(code="OK1").exists())

    def test_product_in_orders_cannot_be_deleted(self):
        p = make_product(stock=2)
        create_order(items=[{"product_id": p.id, "variant_id": None, "qty": 1}], customer=CUSTOMER)
        self.client.post(reverse("dashboard:product_delete", args=[p.pk]))
        self.assertTrue(Product.objects.filter(pk=p.pk).exists())

    def test_reports_and_csv(self):
        p = make_product(stock=2)
        create_order(items=[{"product_id": p.id, "variant_id": None, "qty": 1}], customer=CUSTOMER)
        r = self.client.get(reverse("dashboard:reports"))
        self.assertEqual(r.context["agg"]["count"], 1)
        csv = self.client.get(reverse("dashboard:reports") + "?export=csv")
        self.assertIn("text/csv", csv["Content-Type"])

    def test_brand_and_homepage_section_admin_forms(self):
        from catalog.models import Brand
        from core.models import HomepageSection
        self.assertEqual(self.client.get(reverse("dashboard:brand_create")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard:home_section_list")).status_code, 200)
        brand = Brand.objects.get(english_name="SHEGLAM")
        section = HomepageSection.objects.get(section_type=HomepageSection.SHEGLAM)
        self.assertEqual(section.brand_id, brand.pk)
        self.assertEqual(self.client.get(reverse("dashboard:home_section_edit", args=[section.pk])).status_code, 200)
