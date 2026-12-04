from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.testutils import CacheClearMixin

from .models import Ticket

DATA = {"name": "سارا", "phone": "09123456789", "email": "", "category": "order", "title": "سفارش من", "order_code": "", "body": "سلام، سفارشم نرسیده", "website": ""}


class TicketTests(CacheClearMixin, TestCase):
    def create(self, client=None, **extra):
        return (client or self.client).post(reverse("support:new"), {**DATA, **extra})

    def test_submit_gets_unique_number_and_message(self):
        r = self.create()
        t = Ticket.objects.get()
        self.assertRedirects(r, reverse("support:detail", args=[t.number]))
        self.assertTrue(t.number.startswith("TK-"))
        self.assertEqual(t.messages.count(), 1)
        self.create()
        self.assertEqual(len({t.number for t in Ticket.objects.all()}), 2)

    def test_honeypot_blocks_bots(self):
        self.create(website="http://spam")
        self.assertFalse(Ticket.objects.exists())

    def test_creation_rate_limited(self):
        for _ in range(6):
            self.create()
        self.assertEqual(Ticket.objects.count(), 5)

    def test_tracking_requires_matching_phone(self):
        self.create()
        t = Ticket.objects.get()
        fresh = self.client_class()
        self.assertEqual(fresh.get(reverse("support:detail", args=[t.number])).status_code, 302)
        r = fresh.post(reverse("support:track"), {"number": t.number, "phone": "09120000000"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(fresh.get(reverse("support:detail", args=[t.number])).status_code, 302)
        r = fresh.post(reverse("support:track"), {"number": t.number.lower(), "phone": "۰۹۱۲۳۴۵۶۷۸۹"})
        self.assertRedirects(r, reverse("support:detail", args=[t.number]))
        self.assertContains(fresh.get(reverse("support:detail", args=[t.number])), "سفارشم نرسیده")

    def test_tracking_rate_limited(self):
        self.create()
        t = Ticket.objects.get()
        fresh = self.client_class()
        for _ in range(8):
            fresh.post(reverse("support:track"), {"number": "TK-0000000", "phone": "09120000000"})
        r = fresh.post(reverse("support:track"), {"number": t.number, "phone": t.phone})  # correct data, but throttled
        self.assertEqual(r.status_code, 200)  # no redirect
        self.assertEqual(fresh.get(reverse("support:detail", args=[t.number])).status_code, 302)

    def test_customer_reply_and_staff_reply_and_close(self):
        self.create()
        t = Ticket.objects.get()
        self.client.post(reverse("support:reply", args=[t.number]), {"body": "لطفاً پیگیری کنید"})
        t.refresh_from_db()
        self.assertEqual((t.status, t.messages.count()), ("customer_reply", 2))

        staff = get_user_model().objects.create_user("staff", password="pw-12345-xyz", is_staff=True)
        self.client.force_login(staff)
        url = reverse("dashboard:ticket_detail", args=[t.pk])
        self.client.post(url, {"action": "reply", "body": "پیگیری شد"})
        t.refresh_from_db()
        self.assertEqual((t.status, t.messages.count()), ("answered", 3))
        self.client.post(url, {"action": "status", "status": "closed"})
        t.refresh_from_db()
        self.assertEqual(t.status, "closed")
        self.client.post(url, {"action": "reply", "body": "بعد از بستن"})
        self.assertEqual(t.messages.count(), 3)

        customer = self.client_class()
        customer.post(reverse("support:track"), {"number": t.number, "phone": t.phone})
        self.assertContains(customer.get(reverse("support:detail", args=[t.number])), "پیگیری شد")
        customer.post(reverse("support:reply", args=[t.number]), {"body": "بعد از بستن"})
        self.assertEqual(t.messages.count(), 3)
