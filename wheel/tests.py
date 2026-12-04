import re
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from core.models import SiteAppearance, SiteSettings
from core.testutils import CacheClearMixin, make_product
from orders.models import Coupon
from orders.pricing import compute_quote

from . import hunt
from .models import Prize, Spin
from .services import pick_prize

TOKEN_RE = re.compile(r'name="token" value="([^"]+)"')


def unlock(client):
    s = client.session
    s["hunt_found"] = list(hunt.KEYS)
    s.save()


def token_from(response):
    m = TOKEN_RE.search(response.content.decode())
    return m.group(1) if m else None


class TicketHuntTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.product = make_product()

    def page_urls(self):
        return {
            "home": reverse("core:home"), "shop": reverse("catalog:list"), "product": self.product.get_absolute_url(),
            "about": reverse("core:page", args=["about"]), "contact": reverse("support:new"),
        }

    def test_each_of_the_five_pages_hides_a_ticket(self):
        for key, url in self.page_urls().items():
            r = self.client.get(url)
            self.assertContains(r, 'class="hunt"', msg_prefix=key)
            self.assertEqual(hunt.read_token(token_from(r)), key)
        # other pages must NOT contain tickets
        self.assertNotContains(self.client.get(reverse("core:page", args=["faq"])), 'class="hunt"')
        self.assertNotContains(self.client.get(reverse("orders:cart")), 'class="hunt"')

    def test_floating_hunt_panel_is_present_on_every_target_page(self):
        for key, url in self.page_urls().items():
            response = self.client.get(url)
            self.assertContains(response, 'id="huntbar"', msg_prefix=key)
            self.assertContains(response, "صفحه‌ی اصلی", msg_prefix=key)
            self.assertContains(response, "تماس با ما", msg_prefix=key)

    def test_position_changes_between_visits(self):
        spots = {re.search(r'style="([^"]+)"', self.client.get(reverse("core:home")).content.decode().split('class="hunt"')[1]).group(1)
                 for _ in range(15)}
        self.assertGreater(len(spots), 3)

    def test_finding_all_five_unlocks(self):
        for i, (key, url) in enumerate(self.page_urls().items(), start=1):
            r = self.client.post(reverse("wheel:ticket"), {"token": token_from(self.client.get(url))}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual((r.json()["ok"], r.json()["found"], r.json()["unlocked"]), (True, i, i == 5))
        self.assertTrue(hunt.unlocked(self.client))
        # found tickets are no longer rendered
        self.assertNotContains(self.client.get(reverse("core:home")), 'class="hunt"')

    def test_same_ticket_twice_counts_once(self):
        t = token_from(self.client.get(reverse("core:home")))
        self.client.post(reverse("wheel:ticket"), {"token": t})
        r = self.client.post(reverse("wheel:ticket"), {"token": t}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual((r.json()["already"], r.json()["found"]), (True, 1))

    def test_forged_tampered_and_empty_tokens_rejected(self):
        t = token_from(self.client.get(reverse("core:home")))
        for bad in ("", "abc", t[:-3] + "xyz", t.upper()):
            r = self.client.post(reverse("wheel:ticket"), {"token": bad}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(r.status_code, 400, bad)
        self.assertEqual(hunt.found_count(self.client), 0)

    def test_expired_token_rejected(self):
        from django.core import signing
        old = signing.dumps({"p": "home", "n": "x"}, salt=hunt.SALT)
        self.assertEqual(hunt.read_token(old), "home")
        from unittest import mock
        with mock.patch("django.core.signing.time.time", return_value=__import__("time").time() + hunt.TOKEN_MAX_AGE + 60):
            self.assertIsNone(hunt.read_token(old))

    def test_progress_is_per_visitor(self):
        self.client.post(reverse("wheel:ticket"), {"token": token_from(self.client.get(reverse("core:home")))})
        other = self.client_class()
        self.assertEqual(hunt.found_count(other), 0)
        self.assertEqual(hunt.found_count(self.client), 1)

    def test_disabled_wheel_hides_tickets_and_blocks_clicks(self):
        t = token_from(self.client.get(reverse("core:home")))
        c = SiteSettings.load()
        c.wheel_enabled = False
        c.save()
        self.assertNotContains(self.client.get(reverse("core:home")), 'class="hunt"')
        self.assertEqual(self.client.post(reverse("wheel:ticket"), {"token": t}).status_code, 403)

    def test_hint_is_one_time_and_only_for_unfound_page(self):
        t1 = token_from(self.client.get(reverse("core:home")))
        t2 = token_from(self.client.get(reverse("catalog:list")))
        self.assertEqual(self.client.post(reverse("wheel:hint"), {"token": "bad"}).status_code, 400)
        self.assertEqual(self.client.post(reverse("wheel:hint"), {"token": t1}).status_code, 200)
        self.assertEqual(self.client.post(reverse("wheel:hint"), {"token": t2}).status_code, 409)  # already used
        self.assertIn("melvia_hunt_hint", self.client.cookies)
        # The one-use hint persists even if the session is cleared or the visitor returns later.
        self.client.cookies.pop("sessionid", None)
        self.assertEqual(self.client.post(reverse("wheel:hint"), {"token": t2}).status_code, 409)

    def test_hint_not_consumed_on_page_without_ticket(self):
        t = token_from(self.client.get(reverse("core:home")))
        self.client.post(reverse("wheel:ticket"), {"token": t})  # found home
        self.assertEqual(self.client.post(reverse("wheel:hint"), {"token": t}).status_code, 400)
        self.assertNotIn("melvia_hunt_hint", self.client.cookies)

    def test_wheel_is_embedded_in_all_pages_and_no_standalone_wheel_url_exists(self):
        Prize.objects.create(label="پوچ", kind="none", weight=1)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "🎡 بلیت‌ها رو پیدا کن!")
        self.assertContains(r, "با ۵ بلیت، گردونه‌ی شانس باز می‌شه")
        self.assertContains(r, "data-hunt-wheel hidden")
        unlock(self.client)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'data-hunt-wheel')
        self.assertNotContains(r, 'data-hunt-wheel hidden')
        self.assertEqual(self.client.get("/wheel/").status_code, 404)

    def test_fifth_ticket_does_not_redirect_to_a_separate_page(self):
        for key, url in self.page_urls().items():
            r = self.client.get(url)
            token = token_from(r)
            response = self.client.post(reverse("wheel:ticket"), {"token": token}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(response.json()["unlocked"])
        self.assertNotIn("wheel_url", response.json())
        self.assertEqual(response.json()["page"], "contact")


class WheelSpinTests(CacheClearMixin, TestCase):
    def setUp(self):
        super().setUp()
        appearance = SiteAppearance.load()
        appearance.active_mode = "classic"
        appearance.save()
        self.empty = Prize.objects.create(label="پوچ", kind="none", weight=0)  # weight 0: must still be forced on spin 1
        self.win = Prize.objects.create(label="۲٫۲۵٪", kind="percent", value=Decimal("2.25"), weight=10, valid_days=7)

    def spin(self, phone="09123456789", client=None, unlocked=True):
        c = client or self.client
        if unlocked:
            unlock(c)
        return c.post(reverse("wheel:spin"), {"phone": phone})

    def test_locked_until_five_tickets(self):
        r = self.spin(unlocked=False)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Spin.objects.exists())

    def test_first_spin_is_always_empty_with_second_chance(self):
        for i in range(10):
            Spin.objects.all().delete()
            c = self.client_class()
            d = self.spin(f"0912000{i:04d}", c).json()
            self.assertEqual((d["kind"], d["coupon"], d["second_chance"], d["sequence"]), ("none", None, True, 1))
        self.assertEqual(Coupon.objects.count(), 0)

    def test_second_spin_must_use_the_same_phone_as_demo_spin(self):
        self.spin("09123456789")
        response = self.spin("09120000001")
        self.assertEqual(response.status_code, 409)
        self.assertIn("همان شماره", response.json()["message"])
        self.assertEqual(Spin.objects.filter(phone="09123456789").count(), 1)
        self.assertFalse(Spin.objects.filter(phone="09120000001").exists())

    def test_second_spin_is_weighted_draw_and_creates_unique_coupon(self):
        self.spin()
        d = self.spin().json()
        self.assertTrue(d["ok"])
        self.assertEqual((d["kind"], d["sequence"], d["second_chance"]), ("percent", 2, False))
        c = Coupon.objects.get(code=d["coupon"]["code"])
        self.assertEqual((c.type, c.value, c.max_uses, c.restricted_phone, c.source), ("percent", Decimal("2.25"), 1, "09123456789", "wheel"))
        self.assertEqual(Spin.objects.filter(phone="09123456789").count(), 2)
        self.assertEqual(Spin.objects.get(sequence=2).coupon_id, c.id)
        self.assertTrue(Spin.objects.get(sequence=1).forced_empty)

    def test_fractional_percent_is_applied_to_price(self):
        c = Coupon(code="X", type="percent", value=Decimal("2.25"))
        self.assertEqual(compute_quote(100000, c, occasion_discount_percent=0).discount, 2250)
        self.assertEqual(compute_quote(999, c, occasion_discount_percent=0).discount, 22)  # floored to whole toman

    def test_no_third_spin_and_no_second_coupon(self):
        self.spin()
        self.spin()
        r = self.spin()
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Spin.objects.count(), 2)
        self.assertEqual(Coupon.objects.count(), 1)

    def test_phone_limit_across_browsers(self):
        self.spin()
        self.spin()
        self.assertEqual(self.spin(client=self.client_class()).status_code, 409)  # same phone, new browser

    def test_session_limit_with_different_phones(self):
        self.spin("09120000001")
        self.spin("09120000002")
        self.assertEqual(self.spin("09120000003").status_code, 409)

    def test_phone_variants_are_the_same_phone(self):
        self.spin("09123456789")
        self.spin("۰۹۱۲۳۴۵۶۷۸۹")
        self.assertEqual(self.spin("+989123456789", self.client_class()).status_code, 409)

    def test_ip_daily_limit(self):
        for i in range(3):  # 3 visitors x 2 spins = 6 allowed
            c = self.client_class()
            self.assertEqual(self.spin(f"0912000010{i}", c).status_code, 200)
            self.assertEqual(self.spin(f"0912000010{i}", c).status_code, 200)
        self.assertEqual(self.spin("09120000199", self.client_class()).status_code, 409)

    def test_first_spin_stays_empty_even_if_empty_prize_row_was_deleted(self):
        self.empty.delete()
        first = self.spin().json()
        self.assertEqual((first["kind"], first["second_chance"]), ("none", True))
        # The empty prize is restored as an active wheel slice before it is returned.
        self.assertTrue(Prize.objects.filter(kind=Prize.NONE, is_active=True).exists())
        second = self.spin().json()
        self.assertEqual(second["kind"], "percent")

    def test_free_shipping_and_fixed_prizes(self):
        Prize.objects.update(is_active=False)
        Prize.objects.create(label="ارسال رایگان", kind="free_shipping", weight=1)
        c = self.client_class()
        self.assertEqual(self.spin("09120000001", c).json()["kind"], "none")
        d = self.spin("09120000001", c).json()
        self.assertEqual(d["kind"], "free_shipping")
        Prize.objects.filter(kind=Prize.PERCENT).update(is_active=False)
        Prize.objects.filter(kind=Prize.FREE_SHIPPING).update(is_active=False)
        Prize.objects.create(label="۵۰ هزار", kind="fixed", value=50000, weight=1)
        c2 = self.client_class()
        self.assertEqual(self.spin("09120000002", c2).json()["kind"], "none")
        d = self.spin("09120000002", c2).json()
        self.assertEqual(Coupon.objects.get(code=d["coupon"]["code"]).value, 50000)

    def test_invalid_phone_and_disabled_wheel(self):
        self.assertEqual(self.spin("abc").status_code, 400)
        c = SiteSettings.load()
        c.wheel_enabled = False
        c.save()
        self.assertEqual(self.spin().status_code, 403)

    def test_empty_prize_is_restored_if_all_prizes_were_deleted(self):
        Prize.objects.all().delete()
        d = self.spin().json()
        self.assertEqual((d["kind"], d["second_chance"]), ("none", True))
        self.assertEqual(self.spin().status_code, 409)  # there is no active prize for the second draw

    def test_weights_respected(self):
        a = Prize.objects.create(label="a", kind="none", weight=1000)
        heavy = [Prize(label="h", weight=99), Prize(label="l", weight=1)]
        self.assertGreater([pick_prize(heavy).label for _ in range(2000)].count("h"), 1800)
        self.assertEqual(pick_prize([a]), a)

    def test_wheel_coupon_works_only_for_its_phone(self):
        self.spin()
        code = self.spin().json()["coupon"]["code"]
        c = Coupon.objects.get(code=code)
        self.assertIsNone(c.usage_error(100000, "09123456789"))
        self.assertIsNotNone(c.usage_error(100000, "09999999999"))


class SeedPrizesTests(TestCase):
    def test_default_prizes_are_2_to_4_percent_in_quarter_steps_plus_empty(self):
        call_command("seed_initial")
        percents = sorted(p.value for p in Prize.objects.filter(kind="percent"))
        self.assertEqual(percents, [Decimal(x) for x in ("2", "2.25", "2.5", "2.75", "3", "3.25", "3.5", "3.75", "4")])
        self.assertEqual(Prize.objects.filter(kind="none").count(), 1)
        call_command("seed_initial")  # idempotent: does not duplicate / overwrite admin edits
        self.assertEqual(Prize.objects.count(), 10)
