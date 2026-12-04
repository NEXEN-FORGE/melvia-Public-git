from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Product, ProductVariant, StockMovement
from catalog.models import Review
from core.models import SiteAppearance, SiteSettings
from core.testutils import CacheClearMixin, make_product, make_variant

from .models import Coupon, Order
from .pricing import compute_quote
from .services import OrderError, change_status, create_order

CUSTOMER = {"full_name": "سارا", "phone": "09123456789", "province": "تهران", "city": "تهران",
            "address": "خیابان آزادی، پلاک ۱", "postal_code": "", "payment_method": "cod", "note": "", "accept_terms": "on"}


def cfg(**kw):
    c = SiteSettings.load()
    for k, v in kw.items():
        setattr(c, k, v)
    c.save()
    return c


class QuoteTests(TestCase):
    def setUp(self):
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        cfg(shipping_fee=40000, free_shipping_threshold=500000)

    def test_shipping_added_below_threshold(self):
        q = compute_quote(100000, None)
        self.assertEqual((q.shipping_fee, q.total, q.free_shipping), (40000, 140000, False))
        self.assertEqual(q.remaining_for_free, 400000)

    def test_free_shipping_at_threshold(self):
        q = compute_quote(500000, None)
        self.assertEqual((q.shipping_fee, q.total, q.free_shipping), (0, 500000, True))

    def test_threshold_zero_disables_free_shipping(self):
        cfg(free_shipping_threshold=0)
        self.assertEqual(compute_quote(10_000_000, None).shipping_fee, 40000)

    def test_percent_fixed_and_cap(self):
        pct = Coupon(code="P", type=Coupon.PERCENT, value=10)
        self.assertEqual(compute_quote(200000, pct).discount, 20000)
        capped = Coupon(code="P2", type=Coupon.PERCENT, value=50, max_discount=30000)
        self.assertEqual(compute_quote(200000, capped).discount, 30000)
        fixed = Coupon(code="F", type=Coupon.FIXED, value=999999)
        self.assertEqual(compute_quote(200000, fixed).discount, 200000)  # never exceeds subtotal


    def test_occasion_discount_applies_to_all_products_before_coupon(self):
        pct = Coupon(code="STACK", type=Coupon.PERCENT, value=10)
        quote = compute_quote(200000, pct, occasion_discount_percent=2)
        self.assertEqual(quote.seasonal_discount, 4000)
        self.assertEqual(quote.coupon_discount, 19600)
        self.assertEqual(quote.discount, 23600)
        self.assertEqual(quote.total, 176400 + quote.shipping_fee)

    def test_free_shipping_coupon(self):
        c = Coupon(code="FS", type=Coupon.FREE_SHIPPING)
        q = compute_quote(100000, c)
        self.assertEqual((q.shipping_fee, q.total), (0, 100000))


class CouponCheckTests(TestCase):
    def test_rules(self):
        c = Coupon.objects.create(code="abc", type=Coupon.PERCENT, value=10, min_order=1000, max_uses=1)
        self.assertEqual(c.code, "ABC")
        self.assertIsNone(c.usage_error(2000))
        self.assertIn("حداقل", c.usage_error(500))
        c.used_count = 1
        self.assertIn("ظرفیت", c.usage_error(2000))
        c.used_count, c.expires_at = 0, timezone.now() - timedelta(minutes=1)
        self.assertIn("مهلت", c.usage_error(2000))
        c.expires_at, c.is_active = None, False
        self.assertIn("فعال نیست", c.usage_error(2000))
        c.is_active, c.restricted_phone = True, "09120000000"
        self.assertIn("شماره", c.usage_error(2000, "09123456789"))
        self.assertIsNone(c.usage_error(2000, "۰۹۱۲۰۰۰۰۰۰۰"))


class CartFlowTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        cfg(shipping_fee=40000, free_shipping_threshold=1000000, inventory_policy="placed")
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        self.p = make_product(stock=3, price=100000)
        customer = get_user_model().objects.create_user(username=CUSTOMER["phone"], password="test-pass-123")
        self.client.force_login(customer)

    def add(self, product, qty=1, **extra):
        return self.client.post(reverse("orders:add", args=[product.pk]), {"qty": qty, **extra}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    def test_cart_add_and_checkout_require_login(self):
        self.client.logout()
        add_response = self.add(self.p, 1)
        checkout_response = self.client.get(reverse("orders:checkout"))
        self.assertEqual(add_response.status_code, 302)
        self.assertEqual(checkout_response.status_code, 302)
        self.assertIn(reverse("accounts:login"), add_response.url)
        self.assertIn(reverse("accounts:login"), checkout_response.url)
        self.assertFalse(Order.objects.exists())

    def test_add_update_remove(self):
        r = self.add(self.p, 2)
        self.assertEqual(r.json()["count"], 2)
        key = f"{self.p.id}:0"
        self.client.post(reverse("orders:update"), {"key": key, "qty": 3})
        self.assertContains(self.client.get(reverse("orders:cart")), "۳۰۰٬۰۰۰ تومان")
        self.client.post(reverse("orders:update"), {"key": key, "action": "remove"})
        self.assertContains(self.client.get(reverse("orders:cart")), "سبد خرید شما خالی است")

    def test_cannot_exceed_stock(self):
        r = self.add(self.p, 4)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.add(self.p, 3).status_code, 200)
        self.assertEqual(self.add(self.p, 1).status_code, 400)  # 3 already in cart

    def test_variant_required_and_variant_stock(self):
        v = make_variant(self.p, "قرمز", 2)
        self.assertEqual(self.add(self.p).status_code, 400)
        self.assertEqual(self.add(self.p, 2, variant=v.id).status_code, 200)
        self.assertEqual(self.add(self.p, 1, variant=v.id).status_code, 400)

    def test_checkout_creates_order_and_deducts_stock(self):
        self.add(self.p, 2)
        r = self.client.post(reverse("orders:checkout"), CUSTOMER)
        order = Order.objects.get()
        self.assertRedirects(r, reverse("orders:success", args=[order.tracking_code]))
        self.assertTrue(order.tracking_code.startswith("ML-"))
        self.assertEqual((order.subtotal, order.shipping_fee, order.total), (200000, 40000, 240000))
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 1)
        m = StockMovement.objects.get()
        self.assertEqual((m.delta, m.reason, m.reference), (-2, "order", order.tracking_code))
        # cart emptied
        self.assertEqual(self.client.get(reverse("orders:cart")).context["lines"], [])

    def test_checkout_saves_the_seasonal_discount_on_order(self):
        appearance = SiteAppearance.load()
        appearance.active_mode = "yalda"
        appearance.seasonal_discount_percent = 2
        appearance.save()
        self.add(self.p, 1)
        response = self.client.post(reverse("orders:checkout"), CUSTOMER)
        order = Order.objects.get()
        self.assertRedirects(response, reverse("orders:success", args=[order.tracking_code]))
        self.assertEqual((order.subtotal, order.occasion_discount, order.discount, order.total),
                         (100000, 2000, 2000, 138000))

    def test_variant_stock_deducted(self):
        v = make_variant(self.p, "رز", 5)
        self.add(self.p, 2, variant=v.id)
        self.client.post(reverse("orders:checkout"), CUSTOMER)
        v.refresh_from_db()
        self.assertEqual(v.stock, 3)

    def test_checkout_requires_accepting_store_terms(self):
        self.add(self.p, 1)
        payload = dict(CUSTOMER)
        payload.pop("accept_terms", None)
        response = self.client.post(reverse("orders:checkout"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.assertContains(response, "پذیرش شرایط و قوانین خرید لازم است")

    def test_checkout_validation_errors(self):
        self.add(self.p, 1)
        r = self.client.post(reverse("orders:checkout"), {**CUSTOMER, "phone": "123"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_empty_cart_checkout_redirects(self):
        self.assertRedirects(self.client.get(reverse("orders:checkout")), reverse("orders:cart"))

    def test_coupon_applied_through_cart_and_counted(self):
        Coupon.objects.create(code="OFF10", type=Coupon.PERCENT, value=10, max_uses=1)
        self.add(self.p, 2)
        self.client.post(reverse("orders:coupon"), {"code": "off10"})
        self.client.post(reverse("orders:checkout"), CUSTOMER)
        order = Order.objects.get()
        self.assertEqual((order.discount, order.total, order.coupon_code), (20000, 220000, "OFF10"))
        self.assertEqual(Coupon.objects.get(code="OFF10").used_count, 1)
        # exhausted coupon is rejected on the next cart
        self.add(self.p, 1)
        self.client.post(reverse("orders:coupon"), {"code": "OFF10"})
        self.assertNotIn("coupon_code", self.client.session)

    def test_invalid_coupon_rejected(self):
        self.add(self.p, 1)
        self.client.post(reverse("orders:coupon"), {"code": "NOPE"})
        self.assertNotIn("coupon_code", self.client.session)

    def test_free_shipping_threshold_in_order(self):
        p = make_product(name="گران", sku="X9", price=1200000, stock=2)
        self.add(p, 1)
        self.client.post(reverse("orders:checkout"), CUSTOMER)
        o = Order.objects.get()
        self.assertEqual((o.shipping_fee, o.total), (0, 1200000))

    def test_tracking_needs_code_and_phone(self):
        self.add(self.p, 1)
        self.client.post(reverse("orders:checkout"), CUSTOMER)
        o = Order.objects.get()
        url = reverse("orders:track")
        self.assertContains(self.client.post(url, {"code": o.tracking_code, "phone": "09120000000"}), "سفارشی با این مشخصات پیدا نشد")
        r = self.client.post(url, {"code": o.tracking_code.lower(), "phone": "۰۹۱۲۳۴۵۶۷۸۹"})
        self.assertEqual(r.context["order"], o)

    def test_tracking_is_rate_limited(self):
        for _ in range(10):
            self.client.post(reverse("orders:track"), {"code": "ML-AAAAAAAA", "phone": "09120000000"})
        r = self.client.post(reverse("orders:track"), {"code": "ML-AAAAAAAA", "phone": "09120000000"})
        self.assertIsNone(r.context["order"])
        self.assertContains(r, "تعداد تلاش‌ها زیاد")

    def test_success_page_not_public(self):
        self.add(self.p, 1)
        self.client.post(reverse("orders:checkout"), CUSTOMER)
        o = Order.objects.get()
        self.assertEqual(self.client.get(reverse("orders:success", args=[o.tracking_code])).status_code, 200)
        other = self.client_class()
        self.assertEqual(other.get(reverse("orders:success", args=[o.tracking_code])).status_code, 302)


class StockSafetyTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        cfg(inventory_policy="placed")

    def item(self, p, qty=1, v=None):
        return {"product_id": p.id, "variant_id": v.id if v else None, "qty": qty}

    def test_no_overselling(self):
        p = make_product(stock=1)
        create_order(items=[self.item(p)], customer=CUSTOMER)
        with self.assertRaises(OrderError):
            create_order(items=[self.item(p)], customer=CUSTOMER)
        p.refresh_from_db()
        self.assertEqual(p.stock, 0)
        self.assertEqual(Order.objects.count(), 1)

    def test_failed_order_rolls_back_everything(self):
        a, b = make_product(sku="A", stock=5), make_product(name="B", sku="B", stock=1)
        with self.assertRaises(OrderError):
            create_order(items=[self.item(a, 2), self.item(b, 2)], customer=CUSTOMER)
        a.refresh_from_db()
        self.assertEqual(a.stock, 5)
        self.assertFalse(Order.objects.exists())

    def test_same_item_twice_checked_together(self):
        p = make_product(stock=2)
        with self.assertRaises(OrderError):
            create_order(items=[self.item(p, 2), self.item(p, 1)], customer=CUSTOMER)

    def test_cancel_restores_stock_once(self):
        p = make_product(stock=4)
        o = create_order(items=[self.item(p, 3)], customer=CUSTOMER)
        change_status(o.pk, "cancelled")
        p.refresh_from_db()
        self.assertEqual(p.stock, 4)
        with self.assertRaises(OrderError):
            change_status(o.pk, "cancelled")
        self.assertEqual(StockMovement.objects.filter(reason="order_cancel").count(), 1)

    def test_confirmed_policy_deducts_on_confirm(self):
        cfg(inventory_policy="confirmed")
        p = make_product(stock=3)
        o = create_order(items=[self.item(p, 2)], customer=CUSTOMER)
        p.refresh_from_db()
        self.assertEqual(p.stock, 3)  # not yet
        change_status(o.pk, "confirmed")
        p.refresh_from_db()
        self.assertEqual(p.stock, 1)
        change_status(o.pk, "shipped")  # must not deduct twice
        p.refresh_from_db()
        self.assertEqual(p.stock, 1)

    def test_confirmed_policy_cancel_before_confirm_changes_nothing(self):
        cfg(inventory_policy="confirmed")
        p = make_product(stock=3)
        o = create_order(items=[self.item(p, 2)], customer=CUSTOMER)
        change_status(o.pk, "cancelled")
        p.refresh_from_db()
        self.assertEqual(p.stock, 3)

    def test_status_flow_enforced(self):
        p = make_product(stock=3)
        o = create_order(items=[self.item(p)], customer=CUSTOMER)
        with self.assertRaises(OrderError):
            change_status(o.pk, "delivered")  # cannot skip

    def test_wheel_coupon_bound_to_phone(self):
        c = Coupon.objects.create(code="WH-X", type=Coupon.FIXED, value=1000, restricted_phone="09120000000", max_uses=1)
        p = make_product(stock=3)
        with self.assertRaises(OrderError):
            create_order(items=[self.item(p)], customer=CUSTOMER, coupon_code=c.code)
        o = create_order(items=[self.item(p)], customer={**CUSTOMER, "phone": "09120000000"}, coupon_code=c.code)
        self.assertEqual(o.discount, 1000)


class ReviewTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        self.user = get_user_model().objects.create_user("09123456789", password="pw-12345-xyz", first_name="سارا")
        self.p = make_product(stock=5)

    def post_review(self):
        return self.client.post(reverse("catalog:review", args=[self.p.slug]), {"rating": 5, "text": "عالی"})

    def test_requires_delivered_order_with_same_product(self):
        self.client.force_login(self.user)
        self.post_review()
        self.assertFalse(Review.objects.exists())
        o = create_order(items=[{"product_id": self.p.id, "variant_id": None, "qty": 1}], customer=CUSTOMER, user=self.user)
        self.post_review()
        self.assertFalse(Review.objects.exists())  # not delivered yet
        for s in ("confirmed", "shipped", "delivered"):
            change_status(o.pk, s)
        self.post_review()
        r = Review.objects.get()
        self.assertFalse(r.is_approved)
        self.assertNotContains(self.client.get(self.p.get_absolute_url()), "عالی")  # moderation
        r.is_approved = True
        r.save()
        self.assertContains(self.client.get(self.p.get_absolute_url()), "عالی")

    def test_other_product_not_eligible(self):
        self.client.force_login(self.user)
        other = make_product(name="دیگر", sku="O1")
        o = create_order(items=[{"product_id": other.id, "variant_id": None, "qty": 1}], customer=CUSTOMER, user=self.user)
        for s in ("confirmed", "shipped", "delivered"):
            change_status(o.pk, s)
        self.post_review()
        self.assertFalse(Review.objects.exists())
