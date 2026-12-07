"""Single place that decides which provider is used. Swap providers here (or via env), nothing else changes."""
import os

from django.conf import settings

from .base import ProviderNotConfigured
from .providers import image_providers, tts_providers
from .providers.video_replicate import ReplicateVideoProvider


def is_real():
    return settings.AI_MODE == "real"


def mode_label():
    return "REAL AI MODE" if is_real() else "DEMO MODE"


def get_image_provider():
    return image_providers.get_provider()


def get_tts_provider():
    return tts_providers.get_provider()


def get_video_provider():
    """Returns a real provider, or None in demo mode (handlers then make a clearly-marked DEMO clip)."""
    if not is_real():
        return None
    if not settings.REPLICATE_API_TOKEN:
        raise ProviderNotConfigured(
            "Real video generation is on, but REPLICATE_API_TOKEN is missing. "
            "Video providers charge per video, so an account with credits is required."
        )
    return ReplicateVideoProvider()


def capabilities():
    """Status list for the Settings page. Never includes secrets, only yes/no."""
    def row(label, ok, detail):
        return {"label": label, "ok": ok, "detail": detail}

    real = is_real()
    video_ready = bool(settings.REPLICATE_API_TOKEN and os.environ.get("REPLICATE_I2V_MODEL"))
    try:
        tts = tts_providers.get_provider().name
    except ProviderNotConfigured:
        tts = "not configured"
    return [
        row("Script writing & photo analysis", bool(settings.ANTHROPIC_API_KEY),
            "Anthropic API (paid per use)" if settings.ANTHROPIC_API_KEY else "No key: simple offline template only"),
        row("Images", True, image_providers.get_provider().name + (" (placeholder images)" if not real else " (free tier may be rate-limited)")),
        row("Video generation", real and video_ready,
            "Replicate (paid per video)" if real and video_ready else ("DEMO: simulated clips from your photo" if not real else "Not configured: needs REPLICATE_API_TOKEN + model")),
        row("Voice (Telugu / English)", real and tts not in ("demo", "not configured"),
            tts + (" - placeholder beeps only" if tts == "demo" else "")),
        row("FFmpeg merging, subtitles, logo, music", True, "Runs on the server"),
    ]
