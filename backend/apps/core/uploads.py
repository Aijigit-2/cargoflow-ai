"""Upload validation: never trust the file extension or the client's content type."""

from django.conf import settings
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

ALLOWED_IMAGE_FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
MAX_IMAGE_PIXELS = 40_000_000  # ~ 7700×5200; protects against decompression bombs


def validate_image(upload, max_size_mb: int | None = None) -> tuple[str, str]:
    """Check size and real image format. Returns (content_type, extension)."""
    max_size_mb = max_size_mb or settings.MAX_PHOTO_SIZE_MB
    limit = max_size_mb * 1024 * 1024
    if upload.size == 0:
        raise ValidationError({"file": "Файл пустой."}, code="empty_file")
    if upload.size > limit:
        raise ValidationError({"file": f"Файл больше {max_size_mb} МБ."}, code="file_too_large")
    try:
        upload.seek(0)
        with Image.open(upload) as image:
            image_format = image.format
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValidationError({"file": "Слишком большое разрешение."}, code="image_too_large")
            image.verify()  # detects truncated / corrupted files
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ValidationError({"file": "Файл не является изображением или повреждён."}, code="invalid_image") from None
    finally:
        upload.seek(0)
    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError({"file": "Допустимы только JPG, PNG и WEBP."}, code="unsupported_format")
    return ALLOWED_IMAGE_FORMATS[image_format]
