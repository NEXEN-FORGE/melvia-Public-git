from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models

from .imaging import MAX_UPLOAD_BYTES, convert_to_webp


def validate_upload_size(file):
    if file.size > MAX_UPLOAD_BYTES:
        raise ValidationError("حجم تصویر نباید بیشتر از ۸ مگابایت باشد.")


class WebPImageField(models.ImageField):
    """ImageField that stores every new admin/user upload as optimized WebP."""

    def __init__(self, *args, max_size: int = 1600, quality: int = 82, **kwargs):
        self.max_size = max_size
        self.quality = quality
        kwargs.setdefault("validators", [validate_upload_size])
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["max_size"] = self.max_size
        kwargs["quality"] = self.quality
        kwargs.pop("validators", None)
        return name, path, args, kwargs

    def pre_save(self, model_instance, add):
        uploaded = getattr(model_instance, self.attname)
        if uploaded and not uploaded._committed:
            try:
                data = convert_to_webp(uploaded.file, self.max_size, self.quality)
            except Exception as exc:
                # Never silently save the original JPEG/PNG when conversion fails.
                raise ValidationError(
                    "این تصویر قابل تبدیل به WebP نیست. لطفاً یک تصویر سالم با فرمت JPG، PNG یا WebP بارگذاری کنید."
                ) from exc
            webp_name = Path(uploaded.name).with_suffix(".webp").name
            setattr(model_instance, self.attname, ContentFile(data, name=webp_name))
        return super().pre_save(model_instance, add)
