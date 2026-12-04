from django import forms
from django.forms import inlineformset_factory

from catalog.models import Brand, Category, Product, ProductCollection, ProductImage, ProductVariant
from core.models import Banner, HomepageSection, IntegrationSettings, SiteAppearance, SiteSettings
from orders.models import Coupon
from wheel.models import Prize


class StyledMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                continue
            w.attrs.setdefault("class", "input")


class CategoryForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "icon_key", "image", "sort_order", "is_active"]


class ProductForm(StyledMixin, forms.ModelForm):
    homepage_order = forms.IntegerField(
        label="ترتیب نمایش در انتخاب‌های دستی", required=False, min_value=0, initial=0,
        help_text="عدد کمتر زودتر نمایش داده می‌شود؛ برای مرتب‌سازی منتخب‌های ملویا و مجموعه‌ها.",
    )

    def clean_homepage_order(self):
        return self.cleaned_data.get("homepage_order") or 0

    class Meta:
        model = Product
        fields = ["name", "slug", "sku", "brand", "category", "description", "price", "compare_price",
                  "image", "stock", "status", "is_featured", "homepage_order"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class BrandForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Brand
        fields = ["name", "english_name", "slug", "logo", "description", "sort_order", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class ProductCollectionForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = ProductCollection
        fields = ["name", "slug", "description", "products", "is_active"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "products": forms.SelectMultiple(attrs={"size": 10}),
        }


class HomepageSectionForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = HomepageSection
        fields = ["section_type", "title", "selection_method", "brand", "category", "collection",
                  "products", "product_limit", "description", "image", "secondary_image",
                  "button_text", "destination", "sort_order", "is_active"]
        widgets = {
            "products": forms.SelectMultiple(attrs={"size": 10}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "destination": forms.TextInput(attrs={"dir": "ltr"}),
        }

    def clean_product_limit(self):
        value = self.cleaned_data["product_limit"]
        if not 1 <= value <= 24:
            raise forms.ValidationError("تعداد محصولات باید بین ۱ تا ۲۴ باشد.")
        return value


class VariantForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = ["color_name", "hex_color", "finish", "image", "stock", "is_active"]
        widgets = {"hex_color": forms.TextInput(attrs={"type": "color"})}


class ProductImageForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["image", "caption", "alt_text", "sort_order", "is_active"]
        widgets = {"caption": forms.TextInput(attrs={"maxlength": 120}),
                   "alt_text": forms.TextInput(attrs={"maxlength": 160})}


VariantFormSet = inlineformset_factory(
    Product, ProductVariant, form=VariantForm, extra=0, can_delete=True,
    max_num=30, validate_max=True, absolute_max=30,
)
ProductImageFormSet = inlineformset_factory(
    Product, ProductImage, form=ProductImageForm, extra=0, can_delete=True,
    max_num=30, validate_max=True, absolute_max=30,
)


class CouponForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Coupon
        fields = ["code", "type", "value", "max_discount", "min_order", "max_uses", "expires_at", "is_active"]
        widgets = {"expires_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["expires_at"].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean(self):
        data = super().clean()
        t, v = data.get("type"), data.get("value") or 0
        if t == Coupon.PERCENT and not (1 <= v <= 100):
            self.add_error("value", "درصد باید بین ۱ تا ۱۰۰ باشد.")
        if t == Coupon.FIXED and v <= 0:
            self.add_error("value", "مبلغ باید بیشتر از صفر باشد.")
        return data


class PrizeForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Prize
        fields = ["label", "kind", "value", "weight", "min_order", "valid_days", "color", "is_active"]
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}

    def clean(self):
        data = super().clean()
        kind, v = data.get("kind"), data.get("value") or 0
        if kind == Prize.PERCENT and not (1 <= v <= 100):
            self.add_error("value", "درصد باید بین ۱ تا ۱۰۰ باشد.")
        if kind == Prize.FIXED and v <= 0:
            self.add_error("value", "مبلغ باید بیشتر از صفر باشد.")
        return data


class BannerForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Banner
        fields = ["position", "title", "subtitle", "button_text", "link", "image", "sort_order", "is_active"]


class ShippingSettingsForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["shipping_fee", "free_shipping_threshold", "inventory_policy", "low_stock_threshold"]


class PopupSettingsForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["free_shipping_threshold", "popup_enabled", "popup_heading", "popup_text", "popup_delay_seconds"]


class GeneralSettingsForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["announcement_text", "legal_business_name", "support_phone", "business_phone", "support_email",
                  "business_address", "business_postal_code", "support_hours", "instagram_url", "telegram_url",
                  "card_to_card_info", "returns_policy", "enamad_embed_code", "wheel_enabled"]
        widgets = {
            "business_address": forms.Textarea(attrs={"rows": 3}),
            "card_to_card_info": forms.Textarea(attrs={"rows": 3}),
            "returns_policy": forms.Textarea(attrs={"rows": 8}),
            "enamad_embed_code": forms.Textarea(attrs={"rows": 6, "dir": "ltr"}),
            "business_postal_code": forms.TextInput(attrs={"dir": "ltr", "inputmode": "numeric"}),
            "support_phone": forms.TextInput(attrs={"dir": "ltr"}),
            "business_phone": forms.TextInput(attrs={"dir": "ltr"}),
        }


class IntegrationSettingsForm(StyledMixin, forms.ModelForm):
    """Superuser-only form; secret inputs are write-only and blank values preserve stored secrets."""

    recaptcha_secret = forms.CharField(
        label="Secret key محرمانه reCAPTCHA", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    recaptcha_secret_clear = forms.BooleanField(label="پاک کردن Secret key ذخیره‌شده", required=False)

    zarinpal_merchant = forms.CharField(
        label="Merchant ID زرین‌پال", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    zarinpal_merchant_clear = forms.BooleanField(label="پاک کردن Merchant ID ذخیره‌شده", required=False)

    snappay_client_id = forms.CharField(
        label="Client ID اسنپ‌پی", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    snappay_client_id_clear = forms.BooleanField(label="پاک کردن Client ID ذخیره‌شده", required=False)
    snappay_client_secret = forms.CharField(
        label="Client Secret اسنپ‌پی", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    snappay_client_secret_clear = forms.BooleanField(label="پاک کردن Client Secret ذخیره‌شده", required=False)
    snappay_username = forms.CharField(
        label="نام کاربری اسنپ‌پی", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    snappay_username_clear = forms.BooleanField(label="پاک کردن نام کاربری ذخیره‌شده", required=False)
    snappay_password = forms.CharField(
        label="رمز عبور اسنپ‌پی", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    snappay_password_clear = forms.BooleanField(label="پاک کردن رمز عبور ذخیره‌شده", required=False)

    mediana_api_key = forms.CharField(
        label="کلید API مدیانا", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    mediana_api_key_clear = forms.BooleanField(label="پاک کردن کلید مدیانا", required=False)

    sms_api_key = forms.CharField(
        label="کلید API سرویس پیامک عمومی", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    sms_api_key_clear = forms.BooleanField(label="پاک کردن کلید پیامک ذخیره‌شده", required=False)

    shipping_api_token = forms.CharField(
        label="توکن API شرکت حمل", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}, render_value=False),
    )
    shipping_api_token_clear = forms.BooleanField(label="پاک کردن توکن شرکت حمل", required=False)

    enamad_embed_code = forms.CharField(
        label="کد نمایش اینماد", required=False,
        widget=forms.Textarea(attrs={"rows": 5, "dir": "ltr"}),
        help_text="کد رسمی دریافتی از پنل اینماد را وارد کن. این کد در فوتر سایت نمایش داده می‌شود.",
    )

    SECRET_INPUTS = {
        "recaptcha_secret": ("recaptcha_secret_enc", "recaptcha_secret_clear"),
        "zarinpal_merchant": ("zarinpal_merchant_enc", "zarinpal_merchant_clear"),
        "snappay_client_id": ("snappay_client_id_enc", "snappay_client_id_clear"),
        "snappay_client_secret": ("snappay_client_secret_enc", "snappay_client_secret_clear"),
        "snappay_username": ("snappay_username_enc", "snappay_username_clear"),
        "snappay_password": ("snappay_password_enc", "snappay_password_clear"),
        "mediana_api_key": ("mediana_api_key_enc", "mediana_api_key_clear"),
        "sms_api_key": ("sms_api_key_enc", "sms_api_key_clear"),
        "shipping_api_token": ("shipping_api_token_enc", "shipping_api_token_clear"),
    }

    class Meta:
        model = IntegrationSettings
        fields = [
            "recaptcha_enabled", "recaptcha_site_key",
            "zarinpal_enabled", "zarinpal_sandbox",
            "snappay_enabled", "snappay_base_url",
            "sms_provider", "sms_enabled", "sms_order_notifications", "sms_api_url",
            "sms_sender_line", "sms_timeout", "mediana_api_url", "mediana_otp_pattern_code",
            "mediana_timeout", "shipping_api_enabled", "shipping_carrier_name", "shipping_api_url",
            "shipping_auth_header", "shipping_auth_prefix", "shipping_http_method",
            "shipping_tracking_path", "shipping_payload_template", "shipping_timeout",
        ]
        widgets = {
            "snappay_base_url": forms.URLInput(attrs={"dir": "ltr"}),
            "sms_api_url": forms.URLInput(attrs={"dir": "ltr"}),
            "mediana_api_url": forms.URLInput(attrs={"dir": "ltr"}),
            "shipping_api_url": forms.URLInput(attrs={"dir": "ltr"}),
            "shipping_payload_template": forms.Textarea(attrs={"rows": 6, "dir": "ltr"}),
            "shipping_tracking_path": forms.TextInput(attrs={"dir": "ltr"}),
            "shipping_auth_header": forms.TextInput(attrs={"dir": "ltr"}),
            "shipping_auth_prefix": forms.TextInput(attrs={"dir": "ltr"}),
        }

    def __init__(self, *args, site_settings=None, **kwargs):
        self.site_settings = site_settings or SiteSettings.load()
        super().__init__(*args, **kwargs)
        self.fields["enamad_embed_code"].initial = self.site_settings.enamad_embed_code
        for input_name, (model_field, clear_field) in self.SECRET_INPUTS.items():
            try:
                saved = bool(self.instance.pk and self.instance.has_secret(model_field))
            except Exception:
                saved = False
            status = "یک مقدار محرمانه ذخیره شده؛ برای جایگزینی، مقدار جدید وارد کن." if saved else "هنوز مقداری ذخیره نشده است."
            self.fields[input_name].help_text = status + " مقدار واردشده نمایش داده یا دوباره در فرم بازخوانی نمی‌شود."
            self.fields[clear_field].help_text = "در صورت انتخاب، مقدار قبلی حذف می‌شود."

    def _secret_available(self, input_name):
        model_field, clear_field = self.SECRET_INPUTS[input_name]
        return bool(self.cleaned_data.get(input_name)) or (
            not self.cleaned_data.get(clear_field) and self.instance.has_secret(model_field)
        )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("recaptcha_enabled"):
            if not cleaned.get("recaptcha_site_key"):
                self.add_error("recaptcha_site_key", "برای فعال‌سازی، Site key لازم است.")
            if not self._secret_available("recaptcha_secret"):
                self.add_error("recaptcha_secret", "برای فعال‌سازی، Secret key لازم است.")
        if cleaned.get("zarinpal_enabled") and not self._secret_available("zarinpal_merchant"):
            self.add_error("zarinpal_merchant", "برای فعال‌سازی زرین‌پال، Merchant ID لازم است.")
        if cleaned.get("snappay_enabled"):
            for name in ("snappay_client_id", "snappay_client_secret", "snappay_username", "snappay_password"):
                if not self._secret_available(name):
                    self.add_error(name, "برای فعال‌سازی اسنپ‌پی، این مقدار لازم است.")
        if cleaned.get("sms_enabled"):
            provider = cleaned.get("sms_provider")
            if provider == "mediana":
                if not self._secret_available("mediana_api_key"):
                    self.add_error("mediana_api_key", "برای فعال‌سازی مدیانا، کلید API لازم است.")
                if not cleaned.get("mediana_otp_pattern_code"):
                    self.add_error("mediana_otp_pattern_code", "کد پترن OTP را وارد کن.")
            else:
                if not self._secret_available("sms_api_key"):
                    self.add_error("sms_api_key", "برای فعال‌سازی سرویس پیامک عمومی، کلید API لازم است.")
                if not cleaned.get("sms_sender_line"):
                    self.add_error("sms_sender_line", "شماره یا خط خدماتی ارسال‌کننده لازم است.")
        if cleaned.get("shipping_api_enabled"):
            if not cleaned.get("shipping_api_url"):
                self.add_error("shipping_api_url", "برای فعال‌سازی API حمل، آدرس API لازم است.")
            if not self._secret_available("shipping_api_token"):
                self.add_error("shipping_api_token", "برای فعال‌سازی API حمل، توکن لازم است.")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        for input_name, (model_field, clear_field) in self.SECRET_INPUTS.items():
            if self.cleaned_data.get(clear_field):
                setattr(instance, model_field, "")
            value = (self.cleaned_data.get(input_name) or "").strip()
            if value:
                instance.set_secret(model_field, value)
        if commit:
            instance.save()
            site_cfg = self.site_settings
            site_cfg.enamad_embed_code = self.cleaned_data.get("enamad_embed_code", "")
            site_cfg.save(update_fields=["enamad_embed_code"])
        return instance


class StockAdjustForm(forms.Form):
    target = forms.CharField()  # "p:<id>" or "v:<id>"
    delta = forms.IntegerField(min_value=-100000, max_value=100000)
    note = forms.CharField(max_length=200, required=False)

    def clean_delta(self):
        if self.cleaned_data["delta"] == 0:
            raise forms.ValidationError("تغییر نمی‌تواند صفر باشد.")
        return self.cleaned_data["delta"]


class SeasonalAppearanceForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = SiteAppearance
        fields = ["active_mode", "seasonal_effects_enabled", "seasonal_discount_percent", "campaign_enabled", "campaign_title", "campaign_subtitle",
                  "campaign_button_text", "campaign_destination"]
        widgets = {
            "campaign_subtitle": forms.Textarea(attrs={"rows": 3}),
            "campaign_destination": forms.TextInput(attrs={"dir": "ltr"}),
        }
