"""Image generation providers."""
import io
import os
from urllib.parse import quote

import requests
from PIL import Image
from django.conf import settings

from .. import media_tools, replicate_client as rc
from ..base import ProviderError

IMAGE_SIZES = {"9:16": (576, 1024), "16:9": (1024, 576), "1:1": (768, 768)}


class DemoImageProvider:
    """Offline placeholder image (a gradient with the prompt written on it, clearly marked DEMO)."""

    name = "demo"
    is_demo = True

    def generate(self, prompt, aspect="1:1"):
        size = IMAGE_SIZES.get(aspect, (768, 768))
        path = f"/tmp/vasu_demo_{os.getpid()}_{abs(hash(prompt)) % 10**8}.png"
        media_tools.text_card(path, size, "DEMO IMAGE", prompt[:160], footer="Simulated - not AI generated")
        with open(path, "rb") as fh:
            data = fh.read()
        os.remove(path)
        return data, "png"


class PollinationsProvider:
    """Free, no-key image generation via pollinations.ai. Rate-limited; check their terms before commercial use."""

    name = "pollinations"
    is_demo = False

    def generate(self, prompt, aspect="1:1"):
        w, h = IMAGE_SIZES.get(aspect, (768, 768))
        url = f"https://image.pollinations.ai/prompt/{quote(prompt[:800])}?width={w}&height={h}&nologo=true"
        try:
            resp = requests.get(url, timeout=120)
        except requests.RequestException:
            raise ProviderError("The free image service could not be reached. Please try again.")
        if resp.status_code == 429:
            raise ProviderError("The free image service is busy (rate limit). Please wait a minute and retry.")
        if resp.status_code != 200 or "image" not in resp.headers.get("content-type", ""):
            raise ProviderError("The free image service did not return an image. Please try again.")
        try:
            Image.open(io.BytesIO(resp.content)).verify()
        except Exception:
            raise ProviderError("The image service returned an invalid file.")
        return resp.content, "jpg"


class ReplicateImageProvider:
    """Paid. Set REPLICATE_IMAGE_MODEL (and optionally REPLICATE_IMAGE_PROMPT_FIELD / REPLICATE_IMAGE_EXTRA)."""

    name = "replicate"
    is_demo = False

    def generate(self, prompt, aspect="1:1"):
        model = os.environ.get("REPLICATE_IMAGE_MODEL", "").strip()
        if not model:
            raise ProviderError("REPLICATE_IMAGE_MODEL is not set.")
        data = rc.env_json("REPLICATE_IMAGE_EXTRA")
        data[os.environ.get("REPLICATE_IMAGE_PROMPT_FIELD", "prompt")] = prompt
        if os.environ.get("REPLICATE_ASPECT_FIELD"):
            data[os.environ["REPLICATE_ASPECT_FIELD"]] = aspect
        return rc.download(rc.run(model, data), 30), "png"


def get_provider():
    if settings.AI_MODE != "real":
        return DemoImageProvider()
    return ReplicateImageProvider() if settings.IMAGE_PROVIDER == "replicate" else PollinationsProvider()
