from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from core.recaptcha import verify_recaptcha


class GoogleRecaptchaTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().post("/account/login/", {"g-recaptcha-response": "valid-token"}, secure=True, HTTP_HOST="demo.local")

    @override_settings(RECAPTCHA_ENABLED=False, RECAPTCHA_SITE_KEY="", RECAPTCHA_SECRET_KEY="")
    def test_disabled_recaptcha_does_not_block_local_tests(self):
        self.assertTrue(verify_recaptcha(self.request))

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY="site-key", RECAPTCHA_SECRET_KEY="")
    def test_partial_key_pair_fails_closed(self):
        self.assertFalse(verify_recaptcha(self.request))

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY="site-key", RECAPTCHA_SECRET_KEY="secret-key")
    @patch("core.recaptcha.requests.post")
    def test_valid_server_verification_for_correct_host(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"success": True, "hostname": "demo.local"}
        post.return_value = response
        self.assertTrue(verify_recaptcha(self.request))
        self.assertEqual(post.call_args.args[0], "https://www.google.com/recaptcha/api/siteverify")
        self.assertEqual(post.call_args.kwargs["data"]["secret"], "secret-key")

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY="site-key", RECAPTCHA_SECRET_KEY="secret-key")
    @patch("core.recaptcha.requests.post")
    def test_token_for_other_host_is_rejected(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"success": True, "hostname": "example.com"}
        post.return_value = response
        self.assertFalse(verify_recaptcha(self.request))

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY="site-key", RECAPTCHA_SECRET_KEY="secret-key")
    def test_missing_token_is_rejected(self):
        request = RequestFactory().post("/account/login/", {}, secure=True, HTTP_HOST="demo.local")
        self.assertFalse(verify_recaptcha(request))
