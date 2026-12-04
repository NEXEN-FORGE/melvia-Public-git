"""Seasonal appearance selection for Melvia's storefront."""
from calendar import monthrange
from datetime import date, timedelta


THEMES = {
    "classic": {
        "description": "استایل همیشگی ملویا با قهوه‌ای شکلاتی، کرم گرم و طلایی آنتیک؛ آرام، لوکس و بدون تزئینات مناسبتی.",
        "swatches": ["#211A22", "#3B2B3A", "#C9A67C", "#FCF7EF"], "decorations": "✦　✧　✦",
        "label": "ملویا کلاسیک", "emoji": "✦",
        "strip_eyebrow": "امضای همیشگی ملویا",
        "strip_title": "انتخابی ماندگار، با رنگ‌های گرم و طلایی آنتیک",
        "banner_title": "زیبایی با امضای ملویا",
        "banner_subtitle": "برای هر روز و هر سلیقه، انتخابی دلنشین در فروشگاه ملویا.",
        "hero_title": "زیبایی در هر فصل،", "hero_accent": "با ملویا",
        "hero_subtitle": "تجربه‌ای متفاوت از آرایش و مراقبت پوست",
        "meta_color": "#2B100B",
        "sticker_image": "img/stickers/classic.svg",
    },
    "spring": {
        "description": "بهار با صورتی شکوفه، یاسی، سبز ملایم و طلایی روشن؛ پر از حس گل‌های تازه و لطافت.",
        "swatches": ["#493042", "#B77E9A", "#C8A5D3", "#E9D9B6"], "decorations": "🌸　🪻　🌷",
        "label": "بهار", "emoji": "🌸",
        "strip_eyebrow": "بهار در ملویا",
        "strip_title": "شکوفه‌های تازه و رنگ‌های لطیف برای روزهای روشن",
        "banner_title": "بهار تازه، حال‌وهوای تازه",
        "banner_subtitle": "با انتخاب‌های لطیف و رنگ‌های تازه به استقبال روزهای بهاری برو.",
        "hero_title": "بهارِ زیبایی،", "hero_accent": "با ملویا",
        "hero_subtitle": "رنگ‌های تازه برای روزهای روشن‌تر",
        "meta_color": "#245346",
        "sticker_image": "img/stickers/spring.svg",
    },
    "summer": {
        "description": "تابستانِ آفتابی با زرد لیمویی، هلویی، نارنجی مرجانی و شنِ گرم؛ پرانرژی و روشن، بدون آبیِ غالب.",
        "swatches": ["#49251D", "#A94D32", "#E29A45", "#F4D99A"], "decorations": "☀️　🍋　🍑",
        "label": "تابستان", "emoji": "☀️",
        "strip_eyebrow": "تابستانِ رنگ‌ها",
        "strip_title": "رنگ‌های آفتابی و حس‌وحال گرم تابستان",
        "banner_title": "تابستانِ رنگ‌ها در ملویا",
        "banner_subtitle": "انتخاب‌های شاد و درخشان برای روزهای آفتابی.",
        "hero_title": "درخشان مثل تابستان،", "hero_accent": "با ملویا",
        "hero_subtitle": "برای روزهایی پر از رنگ و انرژی",
        "meta_color": "#653322",
        "sticker_image": "img/stickers/summer.svg",
    },
    "autumn": {
        "description": "پاییز سلطنتی با شکلاتی تلخ، مسی، دارچینی و طلایی کهنه؛ گرم و هماهنگ با هویت اصلی ملویا.",
        "swatches": ["#2B100B", "#603526", "#A8643C", "#C69A68"], "decorations": "🍂　🍁　✦",
        "label": "پاییز", "emoji": "🍂",
        "strip_eyebrow": "پاییز سلطنتی",
        "strip_title": "ترکیب شکلاتی، مسی و طلایی؛ قصه‌ی گرم پاییز",
        "banner_title": "پاییزِ دلنشین ملویا",
        "banner_subtitle": "رنگ‌های گرم و انتخاب‌های دوست‌داشتنی برای فصل پاییز.",
        "hero_title": "زیبایی در هر فصل،", "hero_accent": "با ملویا",
        "hero_subtitle": "تجربه‌ای متفاوت از آرایش و مراقبت پوست",
        "meta_color": "#2B100B",
        "sticker_image": "img/stickers/autumn.svg",
    },
    "winter": {
        "description": "زمستانی آرام با سرمه‌ایِ عمیق، نقره‌ای یخی، سفید برفی و آبیِ سردِ محدود.",
        "swatches": ["#142C40", "#355E78", "#B7D4E5", "#F8FCFF"], "decorations": "❄️　✧　☃️",
        "label": "زمستان", "emoji": "❄️",
        "strip_eyebrow": "زمستانِ آرام",
        "strip_title": "درخشش نقره‌ای و حس لطیف روزهای سرد",
        "banner_title": "زمستانی گرم و درخشان با ملویا",
        "banner_subtitle": "انتخاب‌های دوست‌داشتنی برای روزهای سرد و شب‌های بلند.",
        "hero_title": "درخشش روزهای سرد،", "hero_accent": "با ملویا",
        "hero_subtitle": "زیبایی با حس آرامش زمستان",
        "meta_color": "#183447",
        "sticker_image": "img/stickers/winter.svg",
    },
    "nowruz": {
        "description": "نوروز با فیروزه‌ای، یاسیِ سنبل، بنفش ملایم و طلایی هفت‌سین؛ سبزه فقط یک اشارهٔ کوچک است، نه رنگ غالب.",
        "swatches": ["#262336", "#3F777D", "#B9A1C8", "#D8BD78"], "decorations": "🌱　🪻　🥚",
        "label": "نوروز", "emoji": "🪻",
        "strip_eyebrow": "نوروزِ تازه",
        "strip_title": "رنگ‌های نو، عطر بهار و حال خوب هفت‌سین",
        "banner_title": "نوروز مبارک؛ به استقبال تازگی",
        "banner_subtitle": "سال نو را با حال خوب، رنگ‌های تازه و انتخاب‌های ملویا آغاز کن.",
        "hero_title": "سال نو، زیبایی نو،", "hero_accent": "با ملویا",
        "hero_subtitle": "بهار را با انتخابی تازه شروع کن",
        "meta_color": "#43364F",
        "sticker_image": "img/stickers/nowruz.svg",
    },
    "halloween": {
        "description": "هالووین با مشکیِ زغالی و قرمزِ تیره در کنار نارنجی کدو، شکلات و استیکرهای خفاش و آب‌نبات.",
        "swatches": ["#111016", "#24141F", "#9E1E36", "#E78B35"], "decorations": "🎃　🦇　🎁　🍫",
        "label": "هالووین", "emoji": "🎃",
        "strip_eyebrow": "هالووینِ ملویا",
        "strip_title": "ترکیب جسورانه‌ی مشکی، قرمز و نارنجیِ کدو",
        "banner_title": "هالووینِ متفاوت در ملویا",
        "banner_subtitle": "برای استایل‌های جسورانه و رنگ‌هایی که به چشم می‌آیند.",
        "hero_title": "کمی جسورتر،", "hero_accent": "با ملویا",
        "hero_subtitle": "رنگ و خلاقیت برای حال‌وهوای هالووین",
        "meta_color": "#111016",
        "sticker_image": "img/stickers/halloween.svg",
    },
    "black_friday": {
        "description": "بلک‌فرایدی با مشکی، خاکستری گرافیتی و طلایی متالیک؛ مینیمال، شیک و مناسب پیشنهادهای ویژه.",
        "swatches": ["#101116", "#343945", "#D7B45E", "#FFFDF4"], "decorations": "🖤　◆　✦",
        "label": "بلک‌فرایدی", "emoji": "🖤",
        "strip_eyebrow": "پیشنهادهای ویژه ملویا",
        "strip_title": "تخفیف‌های واقعی و قیمت‌های شفاف برای انتخاب آگاهانه",
        "banner_title": "بلک‌فرایدی ملویا",
        "banner_subtitle": "پیشنهادهای واقعی و محصولات تخفیف‌دار را در فروشگاه ببین.",
        "hero_title": "انتخاب‌های ویژه،", "hero_accent": "با ملویا",
        "hero_subtitle": "پیشنهادهای مناسبتی ملویا را از دست نده",
        "meta_color": "#111318",
        "sticker_image": "img/stickers/black_friday.svg",
    },
    "yalda": {
        "description": "یلدای اناری با قرمزِ یاقوتی و زرشکی، همراه سبزِ پوست هندوانه و نقش‌های انار و قاچ هندوانه.",
        "swatches": ["#29101E", "#8F1738", "#C83D4F", "#6B8B54"], "decorations": "🍉　انار　🍉",
        "label": "شب یلدا", "emoji": "🍉",
        "strip_eyebrow": "یلدای اناری",
        "strip_title": "سرخی انار و حالِ گرمِ بلندترین شب سال",
        "banner_title": "یلدای سرخ و دلنشین ملویا",
        "banner_subtitle": "بلندترین شب سال را با رنگ‌های اناری، دانه‌های درخشان و انتخاب‌های ویژه جشن بگیر.",
        "hero_title": "یک شبِ پر از رنگ،", "hero_accent": "با ملویا",
        "hero_subtitle": "حال‌وهوای اناری یلدا در گوشه‌وکنار ملویا",
        "meta_color": "#351323",
        "sticker_image": "img/stickers/yalda.svg",
    },
    "chaharshanbe_suri": {
        "description": "چهارشنبه‌سوری با زغالیِ تیره، قرمزِ آتشین، نارنجیِ اخگر و طلاییِ شعله؛ پرنور و پرانرژی.",
        "swatches": ["#211426", "#9E283B", "#E56D32", "#F0B45B"], "decorations": "🔥　✨　🧡",
        "label": "چهارشنبه‌سوری", "emoji": "🎇",
        "strip_eyebrow": "چهارشنبه‌سوری",
        "strip_title": "شعله‌های گرم، نارنجیِ اخگر و طلاییِ آتش",
        "banner_title": "چهارشنبه‌سوری مبارک",
        "banner_subtitle": "با رنگ‌های گرم و درخشش نور، به استقبال سال نو برو.",
        "hero_title": "درخششِ آخرین شب‌های سال،", "hero_accent": "با ملویا",
        "hero_subtitle": "جشنی گرم با حال‌وهوای آتش و نور",
        "meta_color": "#1C1116",
        "sticker_image": "img/stickers/chaharshanbe_suri.svg",
    },
}

THEME_KEYS = tuple(THEMES.keys())


def last_friday_of_november(year: int) -> date:
    last_day = date(year, 11, monthrange(year, 11)[1])
    return last_day - timedelta(days=(last_day.weekday() - 4) % 7)


def chaharshanbe_suri_date(year: int) -> date:
    """Approximate the Iranian Chaharshanbe Suri evening: Tuesday before March 20."""
    candidate = date(year, 3, 19)
    return candidate - timedelta(days=(candidate.weekday() - 1) % 7)


def is_black_friday_day(today: date) -> bool:
    """Black Friday is a one-day campaign, not a week-long seasonal theme."""
    return today == last_friday_of_november(today.year)


def automatic_theme(today: date) -> str:
    """Choose Iranian annual celebrations first, then other events and seasons."""
    # Yalda is the night around 30 Azar / 20-21 December; allow a small campaign window.
    if today.month == 12 and 20 <= today.day <= 22:
        return "yalda"

    # One-day event window for the Tuesday evening before the final Wednesday of the year.
    if today == chaharshanbe_suri_date(today.year):
        return "chaharshanbe_suri"

    if today.month == 10 and 25 <= today.day <= 31 or today.month == 11 and today.day == 1:
        return "halloween"

    if is_black_friday_day(today):
        return "black_friday"

    # Nowruz usually begins around March 20/21; the short event window gets priority over spring.
    if (today.month == 3 and 18 <= today.day <= 25) or (today.month == 4 and today.day == 1):
        return "nowruz"

    month_day = (today.month, today.day)
    if (3, 26) <= month_day <= (6, 20):
        return "spring"
    if (6, 21) <= month_day <= (9, 21):
        return "summer"
    if (9, 22) <= month_day <= (12, 20):
        return "autumn"
    return "winter"


def build_theme_context(appearance, request, today: date) -> dict:
    """Return the visible theme and set an admin-only session preview when requested."""
    preview = False
    preview_mode = None
    query_mode = (request.GET.get("theme_preview") or "").strip()
    is_staff = bool(getattr(getattr(request, "user", None), "is_staff", False))

    if is_staff and query_mode == "off":
        request.session.pop("melvia_theme_preview", None)
    elif is_staff and query_mode in ("auto", *THEME_KEYS):
        request.session["melvia_theme_preview"] = query_mode

    if is_staff:
        preview_mode = request.session.get("melvia_theme_preview")
        preview = bool(preview_mode)

    selected_mode = preview_mode or getattr(appearance, "active_mode", "auto")
    # A saved Black Friday selection must expire automatically after the event.
    # An explicit staff preview remains available for design review.
    expired_black_friday = selected_mode == "black_friday" and not is_black_friday_day(today) and not preview
    if selected_mode == "auto" or expired_black_friday:
        theme_key = automatic_theme(today)
    elif selected_mode in THEMES:
        theme_key = selected_mode
    else:
        theme_key = "autumn"

    saved_campaign_title = getattr(appearance, "campaign_title", "")
    saved_campaign_subtitle = getattr(appearance, "campaign_subtitle", "")
    saved_campaign_button = getattr(appearance, "campaign_button_text", "")
    saved_campaign_destination = getattr(appearance, "campaign_destination", "")
    if expired_black_friday or _contains_black_friday_copy(saved_campaign_title) or _contains_black_friday_copy(saved_campaign_subtitle):
        saved_campaign_title = ""
        saved_campaign_subtitle = ""
        saved_campaign_button = ""
        saved_campaign_destination = ""

    theme = dict(THEMES[theme_key])
    theme.update({
        "key": theme_key,
        "css_class": f"theme--{theme_key}",
        "preview": preview,
        "preview_mode": preview_mode or "",
        "preview_label": f"پیش‌نمایش {theme['label']}" if preview else "",
        "effects_enabled": getattr(appearance, "seasonal_effects_enabled", True),
        "campaign_enabled": getattr(appearance, "campaign_enabled", True),
        "campaign_title": saved_campaign_title,
        "campaign_subtitle": saved_campaign_subtitle,
        "campaign_button_text": saved_campaign_button,
        "campaign_destination": saved_campaign_destination,
        "discount_percent": 0 if expired_black_friday else get_current_seasonal_discount_percent(appearance, today=today),
    })
    return theme


def _contains_black_friday_copy(value: str) -> bool:
    normalized = (value or "").casefold().replace("‌", " ").replace("-", " ")
    return "بلک فرایدی" in normalized or "black friday" in normalized


def get_current_seasonal_discount_percent(appearance=None, *, today: date | None = None) -> int:
    """Return the configured discount, excluding an expired Black Friday campaign."""
    if appearance is None:
        try:
            from .models import SiteAppearance
            appearance = SiteAppearance.load()
        except Exception:
            # A first boot before the appearance table exists must remain usable.
            return 0
    saved_mode = getattr(appearance, "active_mode", "auto")
    today = today or date.today()
    if saved_mode == "classic" or (saved_mode == "black_friday" and not is_black_friday_day(today)):
        return 0
    try:
        percent = int(getattr(appearance, "seasonal_discount_percent", 0) or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, min(percent, 50))
