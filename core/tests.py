from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from catalog.constants import FORBIDDEN_CATEGORY_NAMES
from core.models import NewsletterSubscriber, SiteSettings
from core.testutils import CacheClearMixin, make_category, make_product
from core.temporal import coarse_time_since


class RelativeProductTimeTests(TestCase):
    def test_relative_time_uses_days_and_hours_without_minutes(self):
        now = timezone.now()
        self.assertEqual(coarse_time_since(now - timedelta(days=2, hours=5), now), "۲ روز پیش")
        self.assertEqual(coarse_time_since(now - timedelta(hours=3, minutes=35), now), "۳ ساعت پیش")
        self.assertEqual(coarse_time_since(now - timedelta(minutes=22), now), "کمتر از یک ساعت پیش")


class HomeTests(CacheClearMixin, TestCase):
    def test_home_renders_without_data(self):
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "MELVIA")
        self.assertContains(r, "data-home-deferred")
        self.assertContains(r, "در حال آماده‌سازی")
        deferred = self.client.get(reverse("core:home_deferred"))
        # Keep the administrator-configured homepage shelves visible even when
        # there are no active products yet; show helpful empty states instead.
        self.assertContains(deferred, "محصولات شیگلم")
        self.assertContains(deferred, "پرفروش‌ترین محصولات")
        self.assertContains(deferred, "منتخب ملویا")
        self.assertContains(deferred, "پرتخفیف‌ترین‌ها")
        self.assertContains(deferred, "ترندها")
        self.assertContains(deferred, "موردعلاقه‌ها")
        self.assertContains(deferred, "جدیدترین تابلوها")
        self.assertContains(deferred, "هنوز محصولی ثبت نشده")
        self.assertNotContains(deferred, "نمونه ۱ - محصول شیگلم")
        self.assertNotContains(deferred, "این متن نمونه است")
        self.assertContains(r, "SHEGLAM")

    def test_home_shows_real_products_and_allowed_categories_only(self):
        make_category("آرایش لب", "lips")
        product = make_product(name="رژ لب مات", price=140000, compare_price=170000)
        from core.models import HomepageSection
        HomepageSection.objects.get(section_type=HomepageSection.PICKS).products.add(product)
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "رژ لب مات")  # product sections are deliberately deferred
        self.assertContains(r, "آرایش لب")
        deferred = self.client.get(reverse("core:home_deferred"))
        self.assertContains(deferred, "رژ لب مات")
        for bad in FORBIDDEN_CATEGORY_NAMES:
            self.assertNotContains(r, bad)

    def test_latest_paintings_are_shown_in_a_separate_home_section(self):
        board_category = make_category("تابلو", "art")
        make_product(name="تابلوی گل", sku="ART-001", category=board_category, price=450000)
        response = self.client.get(reverse("core:home_deferred"))
        self.assertContains(response, "جدیدترین تابلوها")
        self.assertContains(response, "تابلوی گل")
        self.assertContains(response, "مشاهده همه تابلوها")

    def test_home_prioritizes_hero_and_defers_wheel_script(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'rel="preload" as="image"', html=False)
        self.assertContains(response, 'fetchpriority="high"', html=False)
        self.assertContains(response, 'data-wheel-src=', html=False)
        self.assertNotContains(response, 'js/wheel.js" defer', html=False)

    def test_welcome_game_uses_a_standalone_fast_template(self):
        response = self.client.get(reverse("core:welcome_game"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قبل از ورود")
        self.assertNotContains(response, "huntbar")

    def test_homepage_critical_response_is_separate_from_merchandising_fragment(self):
        from django.urls import reverse
        product = make_product(name="محصول فقط در بخش بارگذاری‌شونده", sku="DEFERRED-HOME-1")
        from core.models import HomepageSection
        HomepageSection.objects.get(section_type=HomepageSection.PICKS).products.add(product)
        first = self.client.get(reverse("core:home"))
        self.assertEqual(first.status_code, 200)
        self.assertContains(first, "data-home-deferred")
        self.assertNotContains(first, "محصول فقط در بخش بارگذاری‌شونده")
        fragment = self.client.get(reverse("core:home_deferred"))
        self.assertEqual(fragment.status_code, 200)
        self.assertContains(fragment, "محصول فقط در بخش بارگذاری‌شونده")
        self.assertIn("no-store", fragment["Cache-Control"])

    def test_announcement_uses_free_shipping_threshold(self):
        c = SiteSettings.load()
        c.free_shipping_threshold = 200000
        c.save()
        self.assertContains(self.client.get(reverse("core:home")), "۲۰۰٬۰۰۰")

    def test_free_shipping_popup_on_home_uses_live_threshold(self):
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "promo-popup")
        self.assertContains(r, "ارسال رایگان")
        self.assertContains(r, "۲٬۰۰۰٬۰۰۰")  # default threshold, rendered from the database value
        c = SiteSettings.load()
        c.free_shipping_threshold = 3500000
        c.save()
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "۳٬۵۰۰٬۰۰۰")
        self.assertNotContains(r, "۲٬۰۰۰٬۰۰۰ تومان، ارسال")

    def test_popup_only_on_home_page(self):
        self.assertNotContains(self.client.get(reverse("catalog:list")), "promo-popup")
        self.assertNotContains(self.client.get(reverse("orders:cart")), "promo-popup")
        self.assertNotContains(self.client.get(reverse("core:page", args=["about"])), "promo-popup")

    def test_popup_never_claims_free_shipping_when_it_is_off(self):
        c = SiteSettings.load()
        c.free_shipping_threshold = 0
        c.save()
        self.assertNotContains(self.client.get(reverse("core:home")), "promo-popup")
        c.popup_heading, c.popup_text = "تخفیف پاییزی", "امروز تخفیف داریم"  # custom text without {amount} is fine
        c.save()
        self.assertContains(self.client.get(reverse("core:home")), "تخفیف پاییزی")

    def test_popup_can_be_disabled_and_is_configurable(self):
        c = SiteSettings.load()
        c.popup_enabled = False
        c.save()
        self.assertNotContains(self.client.get(reverse("core:home")), "promo-popup")
        c.popup_enabled, c.popup_delay_seconds, c.popup_button_text, c.popup_destination = True, 5, "ادامه خرید", "/products/?discounted=1"
        c.save()
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'data-delay="5"')
        self.assertContains(r, '<button class="btn btn--dark btn--lg" type="button" data-popup-close>مشاهده محصولات</button>', html=False)
        self.assertNotContains(r, 'href="/products/?discounted=1"', html=False)
        self.assertNotContains(r, "ادامه خرید")

    def test_admin_can_change_amount_from_popup_settings(self):
        from django.contrib.auth import get_user_model
        boss = get_user_model().objects.create_superuser("boss", password="pw-12345-xyz")
        self.client.force_login(boss)
        r = self.client.post(reverse("dashboard:settings", args=["popup"]), {
            "free_shipping_threshold": 4000000, "popup_enabled": "on", "popup_heading": "ارسال رایگان",
            "popup_text": "بالای {amount} تومان رایگان", "popup_delay_seconds": 1})
        self.assertEqual(r.status_code, 302)
        self.client.logout()
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, "بالای ۴٬۰۰۰٬۰۰۰ تومان رایگان")
        self.assertContains(home, 'type="button" data-popup-close>مشاهده محصولات</button>', html=False)
        self.assertEqual(SiteSettings.load().free_shipping_threshold, 4000000)

    def test_seed_fills_old_empty_popup_once_and_respects_later_choices(self):
        from django.core.management import call_command
        SiteSettings.objects.filter(pk=1).delete()
        c = SiteSettings(pk=1, popup_enabled=False, popup_heading="", popup_text="", popup_defaults_applied=False)
        c.save()
        call_command("seed_initial")
        c = SiteSettings.load()
        self.assertTrue(c.popup_enabled)
        self.assertIn("{amount}", c.popup_text)
        c.popup_enabled = False  # the owner turns it off on purpose
        c.save()
        call_command("seed_initial")
        self.assertFalse(SiteSettings.load().popup_enabled)

    def test_static_pages_and_404(self):
        for key in ("about", "guide", "shipping", "returns", "faq", "terms", "privacy", "contact"):
            self.assertEqual(self.client.get(reverse("core:page", args=[key])).status_code, 200, key)
        self.assertEqual(self.client.get(reverse("core:page", args=["nope"])).status_code, 404)

    def test_contact_page_renders_configured_legal_contact_details(self):
        cfg = SiteSettings.load()
        cfg.legal_business_name = "نام آزمایشی صاحب فروشگاه"
        cfg.business_address = "نشانی آزمایشی"
        cfg.business_postal_code = "1234567890"
        cfg.business_phone = "02100000000"
        cfg.support_email = "help@example.invalid"
        cfg.save()
        response = self.client.get(reverse("core:page", args=["contact"]))
        self.assertContains(response, "نام آزمایشی صاحب فروشگاه")
        self.assertContains(response, "1234567890")
        self.assertNotContains(response, "اطلاعات رسمی نشانی و راه‌های تماس باید")

    def test_health_robots_and_sitemap_are_public(self):
        health = self.client.get("/healthz")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.content, b"ok")
        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertContains(robots, "Sitemap: http://testserver/sitemap.xml")
        self.assertContains(robots, "Disallow: /dashboard/")
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, "<urlset")
        self.assertContains(sitemap, "/pages/terms/")
        self.assertContains(sitemap, "/pages/privacy/")

    def test_newsletter(self):
        url = reverse("core:newsletter")
        r = self.client.post(url, {"email": "a@b.com"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r.json()["ok"])
        self.client.post(url, {"email": "a@b.com"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)
        self.assertEqual(self.client.post(url, {"email": "bad"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code, 400)

    def test_every_footer_and_nav_link_resolves(self):
        r = self.client.get(reverse("core:home"))
        fragment = self.client.get(reverse("core:home_deferred"))
        import re
        markup = r.content.decode() + fragment.content.decode()
        links = set(re.findall(r'href="(/[^"#]*)"', markup))
        for link in links:
            if link.startswith(("/static/", "/public/", "/media/")):
                continue
            self.assertIn(self.client.get(link).status_code, (200, 302), link)


class FloodProtectionTests(TestCase):
    def test_search_crawler_detection_is_limited_to_known_user_agent_markers(self):
        from django.test import RequestFactory
        from core.middleware import is_search_crawler

        factory = RequestFactory()
        self.assertTrue(is_search_crawler(factory.get("/products/", HTTP_USER_AGENT="Googlebot/2.1")))
        self.assertTrue(is_search_crawler(factory.get("/products/", HTTP_USER_AGENT="Twitterbot")))
        self.assertFalse(is_search_crawler(factory.get("/products/", HTTP_USER_AGENT="Mozilla/5.0")))

    def test_rate_limited_request_gets_html_429_page_and_retry_after(self):
        from unittest.mock import patch
        from django.test import RequestFactory
        from core.middleware import BasicFloodProtectionMiddleware

        request = RequestFactory().get("/products/")
        middleware = BasicFloodProtectionMiddleware(lambda req: None)
        with patch("core.middleware.hit", return_value=False):
            response = middleware(request)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "60")
        self.assertIn("429 Too Many Requests", response.content.decode("utf-8"))
        self.assertIn("MELVIA RATE LIMIT", response.content.decode("utf-8"))
        self.assertEqual(response["Content-Type"].split(";")[0], "text/html")

    def test_public_static_requests_do_not_consume_app_rate_limit(self):
        from unittest.mock import patch
        from django.test import RequestFactory
        from django.http import HttpResponse
        from core.middleware import BasicFloodProtectionMiddleware

        request = RequestFactory().get("/public/static/css/site.css")
        middleware = BasicFloodProtectionMiddleware(lambda req: HttpResponse("ok"))
        with patch("core.middleware.hit") as limiter:
            response = middleware(request)
        self.assertEqual(response.status_code, 200)
        limiter.assert_not_called()


class AccountTests(CacheClearMixin, TestCase):
    def test_register_login_profile(self):
        r = self.client.post(reverse("accounts:register"), {"full_name": "سارا", "phone": "۰۹۱۲۳۴۵۶۷۸۹", "password1": "Str0ng-pass-91", "password2": "Str0ng-pass-91"})
        self.assertRedirects(r, reverse("accounts:profile"))
        self.client.post(reverse("accounts:logout"))
        r = self.client.post(reverse("accounts:login"), {"username": "09123456789", "password": "Str0ng-pass-91"})
        self.assertRedirects(r, reverse("accounts:profile"))
        profile_response = self.client.get(reverse("accounts:profile"))
        self.assertContains(profile_response, "سارا")
        self.assertContains(profile_response, "علاقه‌مندی‌های من")
        self.assertContains(profile_response, "پروفایل من")
        self.assertNotContains(profile_response, "09123456789")

    def test_weak_password_and_duplicate_phone(self):
        data = {"full_name": "س", "phone": "09123456789", "password1": "123", "password2": "123"}
        self.assertEqual(self.client.post(reverse("accounts:register"), data).status_code, 200)
        ok = {**data, "password1": "Str0ng-pass-91", "password2": "Str0ng-pass-91"}
        self.client.post(reverse("accounts:register"), ok)
        self.client.post(reverse("accounts:logout"))
        r = self.client.post(reverse("accounts:register"), ok)
        self.assertContains(r, "قبلاً ثبت‌نام")


class SystemCheckTests(TestCase):
    def test_django_system_check_is_clean(self):
        from django.core.management import call_command
        call_command("check")

    def test_home_sections_seeded_in_required_order(self):
        from core.models import HomepageSection
        self.assertEqual(
            list(HomepageSection.objects.order_by("sort_order").values_list("section_type", flat=True)),
            ["sheglam", "best_sellers", "picks", "most_discounted", "wheel", "top_rated", "favorites", "about"],
        )

    def test_sheglam_samples_are_drafts_and_brand_page_only_shows_published(self):
        from catalog.models import Brand, Product
        brand = Brand.objects.get(english_name="SHEGLAM")
        samples = Product.objects.filter(brand=brand, sku__startswith="SHEGLAM-DEMO-")
        self.assertEqual(samples.count(), 6)
        self.assertFalse(samples.exclude(status=Product.DRAFT).exists())
        visible = make_product(name="محصول منتشرشده شیگلم")
        visible.brand = brand
        visible.save()
        response = self.client.get(reverse("catalog:brand", args=[brand.slug]))
        self.assertContains(response, "محصول منتشرشده شیگلم")
        self.assertNotContains(response, "نمونه ۱ - محصول شیگلم")

    def test_best_sellers_require_paid_or_delivered_real_sales(self):
        from core.models import HomepageSection
        from orders.models import Order, OrderItem
        from core.testutils import make_product
        p = make_product(name="فروش واقعی")
        section = HomepageSection.objects.get(section_type=HomepageSection.BEST_SELLERS)
        self.assertFalse(self.client.get(reverse("core:home_deferred")).context["homepage_sections"][1]["products"])
        # Create a paid, non-cancelled order item: this is a qualifying sale.
        order = Order.objects.create(status=Order.NEW, is_paid=True, subtotal=100, total=100)
        OrderItem.objects.create(order=order, product=p, name=p.name, unit_price=100, quantity=2)
        home = self.client.get(reverse("core:home_deferred"))
        result = next(x for x in home.context["homepage_sections"] if x["section"].section_type == "best_sellers")
        self.assertEqual(list(result["products"])[0].pk, p.pk)

    def test_top_rated_uses_only_approved_real_reviews(self):
        from django.contrib.auth import get_user_model
        from catalog.models import Review
        from core.models import HomepageSection
        product = make_product(name="محصول با نظر تأییدشده")
        customer = get_user_model().objects.create_user("reviewer", password="pw-12345-xyz")
        Review.objects.create(product=product, user=customer, rating=5, text="تجربه خوب", is_approved=True)
        another = make_product(name="محصول با نظر در انتظار", sku="PENDING-REVIEW-1")
        customer2 = get_user_model().objects.create_user("reviewer2", password="pw-12345-xyz")
        Review.objects.create(product=another, user=customer2, rating=5, text="در انتظار بررسی", is_approved=False)
        response = self.client.get(reverse("core:home_deferred"))
        section = next(x for x in response.context["homepage_sections"] if x["section"].section_type == HomepageSection.TOP_RATED)
        ids = [p.pk for p in section["products"]]
        self.assertIn(product.pk, ids)
        self.assertNotIn(another.pk, ids)


class SeasonalAndMerchandisingTests(CacheClearMixin, TestCase):
    def test_automatic_theme_calendar(self):
        from datetime import date
        from core.themes import automatic_theme
        self.assertEqual(automatic_theme(date(2026, 3, 22)), "nowruz")
        self.assertEqual(automatic_theme(date(2026, 5, 10)), "spring")
        self.assertEqual(automatic_theme(date(2026, 7, 10)), "summer")
        self.assertEqual(automatic_theme(date(2026, 10, 28)), "halloween")
        self.assertEqual(automatic_theme(date(2026, 11, 27)), "black_friday")
        self.assertEqual(automatic_theme(date(2026, 11, 28)), "autumn")
        self.assertEqual(automatic_theme(date(2026, 12, 21)), "yalda")
        self.assertEqual(automatic_theme(date(2026, 3, 17)), "chaharshanbe_suri")
        self.assertEqual(automatic_theme(date(2026, 12, 25)), "winter")


    def test_expired_saved_black_friday_mode_and_banner_return_to_autumn(self):
        from core.models import Banner, SiteAppearance
        appearance = SiteAppearance.load()
        appearance.active_mode = "black_friday"
        appearance.campaign_title = "بلک‌فرایدی در ملویا"
        appearance.campaign_subtitle = "پیشنهادهای ویژه بلک‌فرایدی"
        appearance.seasonal_discount_percent = 2
        appearance.save()
        Banner.objects.create(title="بلک‌فرایدی در ملویا", subtitle="٪۲ تخفیف مناسبتی", is_active=True)
        response = self.client.get(reverse("core:home"))
        self.assertNotContains(response, "بلک‌فرایدی در ملویا")
        self.assertNotContains(response, "پیشنهادهای ویژه بلک‌فرایدی")
        self.assertContains(response, "پاییز سلطنتی")
        self.assertContains(response, "پیشنهادهای ویژه ملویا")

    def test_saved_expired_black_friday_theme_has_no_campaign_discount(self):
        from datetime import date
        from core.models import SiteAppearance
        from core.themes import build_theme_context
        from django.test import RequestFactory
        from django.contrib.auth.models import AnonymousUser
        appearance = SiteAppearance(active_mode="black_friday", seasonal_discount_percent=2)
        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        request.session = {}
        theme = build_theme_context(appearance, request, date(2026, 11, 28))
        self.assertEqual(theme["key"], "autumn")
        self.assertEqual(theme["discount_percent"], 0)

    def test_seasonal_discount_is_enabled_for_festive_themes_and_off_for_classic(self):
        from core.models import SiteAppearance
        from core.themes import get_current_seasonal_discount_percent
        appearance = SiteAppearance.load()
        appearance.active_mode = "yalda"
        appearance.seasonal_discount_percent = 2
        appearance.save()
        self.assertEqual(get_current_seasonal_discount_percent(), 2)
        appearance.active_mode = "classic"
        appearance.save()
        self.assertEqual(get_current_seasonal_discount_percent(), 0)

    def test_staff_can_preview_a_theme_across_storefront_pages(self):
        from django.contrib.auth import get_user_model
        boss = get_user_model().objects.create_superuser("themeboss", password="pw-12345-xyz")
        from core.models import SiteAppearance
        appearance = SiteAppearance.load()
        appearance.active_mode = "autumn"
        appearance.save()
        self.client.force_login(boss)
        self.assertContains(self.client.get(reverse("core:home") + "?theme_preview=winter"), "theme--winter")
        self.assertContains(self.client.get(reverse("catalog:list")), "theme--winter")
        self.assertContains(self.client.get(reverse("catalog:list") + "?theme_preview=off"), "theme--autumn")

    def test_non_staff_cannot_set_theme_preview(self):
        from core.models import SiteAppearance
        appearance = SiteAppearance.load()
        appearance.active_mode = "autumn"
        appearance.save()
        response = self.client.get(reverse("core:home") + "?theme_preview=halloween")
        self.assertNotContains(response, "theme-preview-notice")
        self.assertNotContains(response, "theme--halloween")

    def test_homepage_favorites_are_ranked_by_persisted_likes(self):
        from catalog.models import ProductFavorite
        from core.models import HomepageSection
        first = make_product(name="یک لایک", sku="LIKE-ONE")
        second = make_product(name="دو لایک", sku="LIKE-TWO")
        ProductFavorite.objects.create(product=first, visitor_key="visitor-a")
        ProductFavorite.objects.create(product=second, visitor_key="visitor-b")
        ProductFavorite.objects.create(product=second, visitor_key="visitor-c")
        response = self.client.get(reverse("core:home_deferred"))
        section = next(row for row in response.context["homepage_sections"]
                       if row["section"].section_type == HomepageSection.FAVORITES)
        self.assertEqual([p.pk for p in section["products"]], [second.pk, first.pk])

    def test_discount_filter_and_sort_only_show_real_discounted_products(self):
        from django.urls import reverse
        make_product(name="ده درصد", sku="DISC-10", price=90, compare_price=100)
        make_product(name="پنجاه درصد", sku="DISC-50", price=50, compare_price=100)
        make_product(name="بدون تخفیف", sku="DISC-NO", price=80)
        response = self.client.get(reverse("catalog:list") + "?sort=discount")
        names = [product.name for product in response.context["page"].object_list]
        self.assertEqual(names[:2], ["پنجاه درصد", "ده درصد"])
        self.assertNotIn("بدون تخفیف", names)


class PublicErrorAndTicketRoutingTests(CacheClearMixin, TestCase):
    def test_missing_product_uses_clean_404_page_when_debug_is_disabled(self):
        from django.test import override_settings
        with override_settings(DEBUG=False):
            response = self.client.get("/products/this-product-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "این صفحه فعلاً اینجا نیست", status_code=404)
        self.assertNotContains(response, "No Product matches the given query", status_code=404)
        self.assertNotContains(response, "Using the URLconf defined", status_code=404)

    def test_product_ticket_points_to_newest_active_product(self):
        from core.testutils import make_product
        from django.urls import reverse
        from wheel.models import HuntPage
        older = make_product(name="محصول قدیمی", sku="TICKET-OLD")
        newer = make_product(name="محصول جدید", sku="TICKET-NEW")
        # The seeded page URL can be stale; the storefront must ignore it for this slot.
        HuntPage.objects.update_or_create(
            key="product", defaults={"label": "صفحه‌ی یک محصول", "url_path": older.get_absolute_url(), "is_active": True}
        )
        response = self.client.get(reverse("catalog:list"))
        ticket_page = next(row for row in response.context["hunt_pages"] if row["key"] == "product")
        self.assertEqual(ticket_page["url"], newer.get_absolute_url())


from django.test import override_settings


class WelcomeGateTests(TestCase):
    @override_settings(TESTING=False)
    def test_storefront_pass_uses_cookie_and_keeps_public_urls_clean(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("core:welcome_game"), response["Location"])

        game = self.client.get(reverse("core:welcome_game"))
        self.assertEqual(game.status_code, 200)
        self.assertContains(game, "قبل از ورود")
        challenge_id, expected = next(iter(self.client.session["melvia_welcome_challenges"].items()))

        failed = self.client.post(reverse("core:welcome_verify"), {
            "choice": "not-the-gem", "challenge_id": challenge_id, "next": "/"
        })
        self.assertEqual(failed.status_code, 200)
        self.assertNotIn("melvia_welcome_pass", self.client.cookies)

        challenge_id, expected = next(iter(self.client.session["melvia_welcome_challenges"].items()))
        passed = self.client.post(reverse("core:welcome_verify"), {
            "choice": expected, "challenge_id": challenge_id, "next": "/"
        })
        self.assertEqual(passed.status_code, 302)
        self.assertEqual(passed["Location"], "/")
        self.assertIn("melvia_welcome_pass", self.client.cookies)
        self.assertTrue(self.client.cookies["melvia_welcome_pass"]["httponly"])
        self.assertNotIn("_melvia_tab", passed["Location"])

        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)
        # A clean category link and refresh keep working without query-string tokens.
        from catalog.models import Category
        category, _ = Category.objects.get_or_create(name="آرایش لب", defaults={"icon_key": "lips"})
        category.icon_key = "lips"
        category.save()
        category_response = self.client.get(category.get_absolute_url())
        self.assertEqual(category_response.status_code, 200)
        self.assertNotIn("_melvia_tab", category_response.request["QUERY_STRING"])

    @override_settings(TESTING=False)
    def test_parallel_challenges_remain_independent_but_success_sets_browser_cookie(self):
        self.client.get(reverse("core:welcome_game"))
        first_challenge_id, first_answer = next(iter(self.client.session["melvia_welcome_challenges"].items()))
        self.client.get(reverse("core:welcome_game"))
        challenges = self.client.session["melvia_welcome_challenges"]
        self.assertGreaterEqual(len(challenges), 2)
        self.assertIn(first_challenge_id, challenges)
        second_id = next(key for key in challenges if key != first_challenge_id)
        second_answer = challenges[second_id]
        response = self.client.post(reverse("core:welcome_verify"), {
            "choice": second_answer, "challenge_id": second_id, "next": "/"
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn("melvia_welcome_pass", self.client.cookies)
        self.assertIn(first_challenge_id, self.client.session["melvia_welcome_challenges"])
        # The successful browser pass is shared by tabs; no signed pass leaks into URLs.
        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)

    @override_settings(TESTING=False)
    def test_open_redirect_is_not_allowed_and_legacy_token_is_stripped(self):
        self.client.get(reverse("core:welcome_game"))
        challenge_id, expected = next(iter(self.client.session["melvia_welcome_challenges"].items()))
        response = self.client.post(reverse("core:welcome_verify"), {
            "choice": expected, "challenge_id": challenge_id,
            "next": "https://evil.example/?_melvia_tab=legacy-token"
        })
        self.assertEqual(response["Location"], reverse("core:home"))
        self.assertIn("melvia_welcome_pass", self.client.cookies)
        self.assertNotIn("_melvia_tab", response["Location"])


class PhoneOtpRegistrationTests(CacheClearMixin, TestCase):
    def test_registration_requires_and_accepts_mediana_otp_when_enabled(self):
        from unittest.mock import patch
        from django.test import override_settings
        from django.contrib.auth import get_user_model

        data = {
            "full_name": "سارا", "phone": "09123456789",
            "password1": "Str0ng-pass-91", "password2": "Str0ng-pass-91",
        }
        from types import SimpleNamespace
        test_sms_config = SimpleNamespace(
            sms_provider="mediana", mediana_enabled=True,
            mediana_otp_pattern_code="TEST-PATTERN",
        )
        with override_settings(PHONE_OTP_REQUIRED=True, RECAPTCHA_ENABLED=False):
            with patch("accounts.views.verify_recaptcha", return_value=True), \
                 patch("core.integrations.get_integrations", return_value=test_sms_config), \
                 patch("accounts.views.secrets.randbelow", return_value=12345), \
                 patch("accounts.views.send_otp_sms", return_value=(True, "queued")) as send_otp:
                response = self.client.post(reverse("accounts:register"), data)
                self.assertRedirects(response, reverse("accounts:register_verify"))
                self.assertEqual(get_user_model().objects.filter(username="09123456789").count(), 0)
                send_otp.assert_called_once_with("09123456789", "012345")
                verified = self.client.post(reverse("accounts:register_verify"), {"code": "012345"})
                self.assertRedirects(verified, reverse("accounts:profile"))
                user = get_user_model().objects.get(username="09123456789")
                self.assertEqual(user.first_name, "سارا")
                self.assertTrue(user.check_password("Str0ng-pass-91"))

    def test_registration_otp_rejects_wrong_code(self):
        from unittest.mock import patch
        from django.test import override_settings

        data = {
            "full_name": "سارا", "phone": "09123456788",
            "password1": "Str0ng-pass-91", "password2": "Str0ng-pass-91",
        }
        from types import SimpleNamespace
        test_sms_config = SimpleNamespace(
            sms_provider="mediana", mediana_enabled=True,
            mediana_otp_pattern_code="TEST-PATTERN",
        )
        with override_settings(PHONE_OTP_REQUIRED=True, RECAPTCHA_ENABLED=False):
            with patch("accounts.views.verify_recaptcha", return_value=True), \
                 patch("core.integrations.get_integrations", return_value=test_sms_config), \
                 patch("accounts.views.secrets.randbelow", return_value=12345), \
                 patch("accounts.views.send_otp_sms", return_value=(True, "queued")):
                self.client.post(reverse("accounts:register"), data)
                response = self.client.post(reverse("accounts:register_verify"), {"code": "999999"})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "کد واردشده درست نیست")
