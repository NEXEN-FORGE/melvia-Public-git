import secrets
from datetime import timedelta
from random import SystemRandom

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.utils import unique_code
from orders.models import Coupon

from .models import Prize, Spin

_rng = SystemRandom()
MAX_SPINS_PER_PHONE = 2          # spin #1 is always the empty prize, spin #2 is the real draw
MAX_SPINS_PER_IP_PER_DAY = 6


class SpinDenied(Exception):
    pass


def pick_prize(prizes):
    return _rng.choices(prizes, weights=[p.weight for p in prizes], k=1)[0]


def make_coupon(prize: Prize, phone: str) -> Coupon | None:
    if prize.kind == Prize.NONE:
        return None
    ctype = {Prize.PERCENT: Coupon.PERCENT, Prize.FIXED: Coupon.FIXED, Prize.FREE_SHIPPING: Coupon.FREE_SHIPPING}[prize.kind]
    coupon = Coupon(
        code=unique_code(Coupon, "code", "WH-", 8), type=ctype,
        value=prize.value if prize.kind != Prize.FREE_SHIPPING else 0,
        min_order=prize.min_order, max_uses=1,
        expires_at=timezone.now() + timedelta(days=prize.valid_days), is_active=True,
        source=Coupon.WHEEL, restricted_phone=phone)
    coupon.save()
    return coupon


@transaction.atomic
def spin(*, phone: str, device_id: str, ip_hash: str) -> Spin:
    """Server-side draw (all rules enforced here). Raises SpinDenied with a Persian message.

    Rules shown in the all-pages ticket panel:
      * spin #1 for a phone is ALWAYS the empty prize ("پوچ"), regardless of weights;
      * after the empty first spin, exactly one second chance remains; spin #2 is weighted;
      * at most 2 spins per phone / per device, 6 per IP per day; one coupon per phone.
    """
    previous = Spin.objects.filter(phone=phone)
    used = previous.count()
    if used >= MAX_SPINS_PER_PHONE:
        raise SpinDenied("با این شماره هر دو شانس گردونه استفاده شده است.")
    if previous.filter(coupon__isnull=False).exists():
        raise SpinDenied("جایزه‌ی این شماره قبلاً صادر شده است.")
    if device_id and Spin.objects.filter(device_id=device_id).count() >= MAX_SPINS_PER_PHONE:
        raise SpinDenied("از این دستگاه هر دو شانس گردونه استفاده شده است.")
    since = timezone.now() - timedelta(days=1)
    if Spin.objects.filter(ip_hash=ip_hash, created_at__gte=since).count() >= MAX_SPINS_PER_IP_PER_DAY:
        raise SpinDenied("تعداد چرخش از این شبکه امروز به حد مجاز رسیده است.")

    sequence = used + 1
    forced = False
    prize = None
    if sequence == 1:
        # The first result must be empty even if an administrator accidentally disabled
        # the empty slice. Ensure that the same empty prize is visible on the wheel.
        prize = Prize.objects.filter(kind=Prize.NONE).order_by("id").first()
        if prize is None:
            prize = Prize.objects.create(label="پوچ", kind=Prize.NONE, weight=0, color="#4d4d4d", is_active=True)
        elif not prize.is_active:
            prize.is_active = True
            prize.save(update_fields=["is_active"])
        forced = True
    if prize is None:
        weighted = list(Prize.objects.filter(is_active=True, weight__gt=0))
        if not weighted:
            raise SpinDenied("در حال حاضر جایزه‌ای برای گردونه تعریف نشده است.")
        prize = pick_prize(weighted)
    coupon = make_coupon(prize, phone)
    try:
        with transaction.atomic():
            return Spin.objects.create(phone=phone, sequence=sequence, forced_empty=forced, device_id=device_id,
                                       ip_hash=ip_hash, prize=prize, coupon=coupon)
    except IntegrityError:
        raise SpinDenied("این چرخش قبلاً ثبت شده است.")


def new_device_token() -> str:
    return secrets.token_hex(16)
