from django.conf import settings
from django.db import models

from core.utils import unique_code


class Ticket(models.Model):
    OPEN, ANSWERED, CUSTOMER_REPLY, CLOSED = "open", "answered", "customer_reply", "closed"
    STATUSES = [(OPEN, "باز"), (ANSWERED, "پاسخ داده شده"), (CUSTOMER_REPLY, "پاسخ مشتری"), (CLOSED, "بسته")]
    SUBJECTS = [("order", "سفارش"), ("product", "محصول"), ("shipping", "ارسال"), ("return", "مرجوعی"), ("other", "سایر")]

    number = models.CharField("شماره تیکت", max_length=14, unique=True, editable=False)
    name = models.CharField("نام", max_length=120)
    phone = models.CharField("شماره موبایل", max_length=11, db_index=True)
    email = models.EmailField("ایمیل", blank=True)
    category = models.CharField("موضوع", max_length=10, choices=SUBJECTS, default="other")
    title = models.CharField("عنوان", max_length=160)
    order_code = models.CharField("کد رهگیری سفارش (اختیاری)", max_length=14, blank=True)
    status = models.CharField("وضعیت", max_length=14, choices=STATUSES, default=OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "تیکت"
        verbose_name_plural = "تیکت‌ها"

    def __str__(self):
        return f"{self.number} - {self.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = unique_code(Ticket, "number", "TK-", 7)
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status != self.CLOSED


class TicketMessage(models.Model):
    CUSTOMER, STAFF = "customer", "staff"
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    author_type = models.CharField(max_length=8, choices=[(CUSTOMER, "مشتری"), (STAFF, "پشتیبانی")])
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    body = models.TextField("متن", max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
