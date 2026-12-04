"""Pure-Pillow image conversion (no Django imports) so it can be tested in isolation."""
from io import BytesIO

from PIL import Image, ImageOps

MAX_UPLOAD_BYTES = 8 * 1024 * 1024


def convert_to_webp(fileobj, max_size: int = 1600, quality: int = 82) -> bytes:
    """Return WebP bytes: EXIF-rotated, metadata stripped, longest side <= max_size, alpha preserved."""
    fileobj.seek(0)
    img = Image.open(fileobj)
    img.load()
    img = ImageOps.exif_transpose(img)  # phone photos: apply rotation, then drop EXIF
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    img = img.convert("RGBA" if has_alpha else "RGB")  # also normalises CMYK / palette / 16-bit
    if max(img.size) > max_size:
        img.thumbnail((max_size, max_size), Image.LANCZOS)
    out = BytesIO()
    img.save(out, "WEBP", quality=quality, method=6)
    return out.getvalue()
