from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from core.models import SiteSettings
from core.ratelimit import client_ip, hit, ip_hash
from core.utils import is_valid_phone, normalize_phone, safe_back

from . import hunt
from .models import Prize
from .services import MAX_SPINS_PER_PHONE, SpinDenied, new_device_token, spin

COOKIE = "melvia_wd"
HINT_COOKIE = "melvia_hunt_hint"
HINT_COOKIE_AGE = 60 * 60 * 24 * 365


def _ajax(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"



@require_POST
def ticket(request):
    """A visitor clicked a hidden ticket."""
    if not SiteSettings.load().wheel_enabled:
        return JsonResponse({"ok": False, "message": "بازی بلیت‌ها فعلاً غیرفعال است."}, status=403)
    if not hit("hunt", client_ip(request), 60, 3600):
        return JsonResponse({"ok": False, "message": "تعداد تلاش‌ها زیاد است؛ کمی بعد دوباره امتحان کنید."}, status=429)
    page = hunt.read_token(request.POST.get("token", ""))
    if page is None:
        resp = {"ok": False, "message": "این بلیت منقضی شده؛ صفحه را دوباره باز کنید."}
        if _ajax(request):
            return JsonResponse(resp, status=400)
        messages.error(request, resp["message"])
        return redirect(safe_back(request, "/"))
    stored = list(request.session.get("hunt_found", []))
    already = page in stored
    if not already:
        stored.append(page)
        request.session["hunt_found"] = stored
    n, done = hunt.found_count(request), hunt.unlocked(request)
    if already:
        msg = "این بلیت را قبلاً پیدا کرده بودی."
    elif done:
        msg = "هر ۵ بلیت پیدا شد! گردونه‌ی شانس باز شد 🎡"
    else:
        msg = f"بلیت پیدا شد! {n} از {hunt.TOTAL}"
    if _ajax(request):
        return JsonResponse({"ok": True, "already": already, "page": page, "found": n, "total": hunt.TOTAL,
                             "unlocked": done, "message": msg})
    messages.success(request, msg)
    return redirect(safe_back(request, "/"))


@require_POST
def hint(request):
    """One permanent hint per browser (signed, long-lived cookie)."""
    page = hunt.read_token(request.POST.get("token", ""))
    if page is None or page in request.session.get("hunt_found", []):
        return JsonResponse({"ok": False, "message": "در این صفحه بلیتی باقی نمانده."}, status=400)
    from django.core import signing
    try:
        hint_used = request.get_signed_cookie(HINT_COOKIE, default="") == "used"
    except signing.BadSignature:
        hint_used = False
    if hint_used:
        return JsonResponse({"ok": False, "message": "راهنما را قبلاً استفاده کرده‌ای؛ فقط یک‌بار قابل استفاده است."}, status=409)
    response = JsonResponse({"ok": True, "message": "بلیت همین‌جاست! دورش درخشان شد ✨"})
    response.set_signed_cookie(HINT_COOKIE, "used", max_age=HINT_COOKIE_AGE, httponly=True, samesite="Lax")
    return response


@require_POST
def wheel_spin(request):
    if not SiteSettings.load().wheel_enabled:
        return JsonResponse({"ok": False, "message": "گردونه شانس فعلاً غیرفعال است."}, status=403)
    if not hunt.unlocked(request):
        left = hunt.TOTAL - hunt.found_count(request)
        return JsonResponse({"ok": False, "message": f"هنوز {left} بلیت مانده؛ گردونه با پیدا کردن همه‌ی ۵ بلیت باز می‌شود."}, status=403)
    if not hit("wheel", client_ip(request), 20, 3600):
        return JsonResponse({"ok": False, "message": "تعداد تلاش‌ها زیاد است؛ بعداً دوباره امتحان کنید."}, status=429)
    if int(request.session.get("hunt_spins", 0)) >= MAX_SPINS_PER_PHONE:
        return JsonResponse({"ok": False, "message": "هر دو شانس گردونه در این مرورگر استفاده شده است."}, status=409)
    phone = normalize_phone(request.POST.get("phone", ""))
    if not is_valid_phone(phone):
        return JsonResponse({"ok": False, "message": "شماره موبایل معتبر نیست."}, status=400)
    # Keep both spins tied to the same number. Otherwise a visitor could
    # accidentally consume the demo spin with one phone and the real draw
    # with another, leaving two unrelated server-side spin histories.
    locked_phone = request.session.get("hunt_spin_phone", "")
    if request.session.get("hunt_spins", 0) and locked_phone and phone != locked_phone:
        return JsonResponse({"ok": False, "message": "برای شانس واقعی باید از همان شمارهٔ چرخش آزمایشی استفاده کنی."}, status=409)
    from django.core import signing
    try:
        device = request.get_signed_cookie(COOKIE, default="")
    except signing.BadSignature:
        device = ""
    new_device = not device
    device = device or new_device_token()
    try:
        result = spin(phone=phone, device_id=device, ip_hash=ip_hash(request))
    except SpinDenied as exc:
        response = JsonResponse({"ok": False, "message": str(exc)}, status=409)
    else:
        request.session["hunt_spins"] = int(request.session.get("hunt_spins", 0)) + 1
        request.session["hunt_spin_phone"] = phone
        coupon = result.coupon
        response = JsonResponse({
            "ok": True, "prize_id": result.prize_id, "label": result.prize.label, "kind": result.prize.kind,
            "sequence": result.sequence, "is_demo": bool(result.forced_empty),
            "second_chance": result.sequence < MAX_SPINS_PER_PHONE and coupon is None,
            "coupon": None if not coupon else {
                "code": coupon.code, "expires": coupon.expires_at.strftime("%Y-%m-%d"), "min_order": coupon.min_order},
        })
    if new_device:
        response.set_signed_cookie(COOKIE, device, max_age=60 * 60 * 24 * 365, httponly=True, samesite="Lax")
    return response
