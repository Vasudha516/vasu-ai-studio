"""Secure upload handling: extension, size and real-content validation. Images are re-encoded (strips EXIF/GPS)."""
import io
import os
import tempfile

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from ai_services import media_tools
from video_generator.services import save_asset

Image.MAX_IMAGE_PIXELS = 50_000_000  # decompression-bomb guard

IMAGE_EXT = {".jpg", ".jpeg", ".png"}
AUDIO_EXT = {".mp3", ".wav", ".m4a"}


class UploadError(ValueError):
    """Message is safe to show to the user."""


def save_image_upload(user, f, kind="image", consent=False):
    if not consent:
        raise UploadError("Please confirm you own this image or have permission to use it.")
    if kind not in ("image", "logo"):
        raise UploadError("Unsupported upload type.")
    ext = os.path.splitext(f.name or "")[1].lower()
    if ext not in IMAGE_EXT:
        raise UploadError("Only JPG, JPEG and PNG images are allowed.")
    limit = settings.MAX_IMAGE_UPLOAD_MB * 1024 * 1024
    if f.size > limit:
        raise UploadError(f"Image is too large. Maximum size is {settings.MAX_IMAGE_UPLOAD_MB} MB.")
    try:
        probe = Image.open(f)
        probe.verify()
        f.seek(0)
        im = Image.open(f)
        if im.format not in ("JPEG", "PNG"):
            raise UploadError("That file is not a real JPG or PNG image.")
        im = ImageOps.exif_transpose(im)
        im.thumbnail((2048, 2048))
        buf = io.BytesIO()
        if kind == "logo":
            im.convert("RGBA").save(buf, "PNG")
            out_ext = "png"
        else:
            im.convert("RGB").save(buf, "JPEG", quality=90)
            out_ext = "jpg"
    except UploadError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise UploadError("That file could not be read as an image.")
    title = os.path.splitext(os.path.basename(f.name))[0][:100]
    return save_asset(user, kind, content=buf.getvalue(), ext=out_ext, title=title, consent=True)


def save_audio_upload(user, f, consent=False):
    if not consent:
        raise UploadError("Please confirm you have the rights to use this audio.")
    ext = os.path.splitext(f.name or "")[1].lower()
    if ext not in AUDIO_EXT:
        raise UploadError("Only MP3, WAV and M4A audio files are allowed.")
    if f.size > settings.MAX_AUDIO_UPLOAD_MB * 1024 * 1024:
        raise UploadError(f"Audio is too large. Maximum size is {settings.MAX_AUDIO_UPLOAD_MB} MB.")
    data = b"".join(f.chunks())
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "in" + ext)
        with open(path, "wb") as fh:
            fh.write(data)
        try:
            seconds = media_tools.probe_duration(path)
        except media_tools.MediaError:
            raise UploadError("That file could not be read as audio.")
    if seconds < 1 or seconds > 900:
        raise UploadError("Audio must be between 1 second and 15 minutes long.")
    title = os.path.splitext(os.path.basename(f.name))[0][:100]
    return save_asset(user, "music", content=data, ext=ext.lstrip("."), title=title, consent=True)
