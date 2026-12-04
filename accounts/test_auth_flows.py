from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch


@override_settings(RECAPTCHA_ENABLED=False)
class PhonePasswordLoginTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="09123456789",
            password="Strong-test-pass-731!",
            first_name="مینا",
        )

    @patch("accounts.views.verify_recaptcha", return_value=True)
    def test_phone_without_password_does_not_log_in(self, _captcha):
        response = self.client.post(reverse("accounts:login"), {"username": self.user.username})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "رمز عبور")

    @patch("accounts.views.verify_recaptcha", return_value=True)
    def test_phone_and_password_log_in(self, _captcha):
        response = self.client.post(reverse("accounts:login"), {
            "username": self.user.username,
            "password": "Strong-test-pass-731!",
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
