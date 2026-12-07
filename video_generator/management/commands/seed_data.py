"""Seed starter categories, curated templates and provider notes. Safe to run repeatedly."""
from django.core.management.base import BaseCommand

from video_generator.models import Announcement, ProviderSetting, TrendingCategory, VideoTemplate

KEEP = "keep the person's face and appearance unchanged"

CATEGORIES = [
    ("instagram-reels", "Trending Instagram Reels", "📱", [
        ("Punchy reel intro", f"Fast push-in, bold lighting, subtle parallax, vertical reel style, {KEEP}"),
        ("Smooth zoom reveal", f"Smooth zoom-out reveal with soft light leaks, {KEEP}"),
    ]),
    ("cinematic", "Cinematic videos", "🎬", [
        ("Golden hour dolly", f"Slow dolly-in, golden hour light, shallow depth of field, film grain, {KEEP}"),
        ("Moody film still", f"Gentle handheld drift, teal and orange grade, soft haze, {KEEP}"),
    ]),
    ("dance", "Dance videos", "💃", [
        ("Festive dance energy", f"Lively rhythmic camera sway, colourful stage lights, joyful mood, {KEEP}"),
    ]),
    ("romantic", "Romantic videos", "💞", [
        ("Soft romantic glow", f"Slow gentle drift, warm bokeh lights, falling petals, dreamy glow, {KEEP}"),
    ]),
    ("birthday", "Birthday videos", "🎂", [
        ("Birthday celebration", f"Colourful balloons and confetti floating, warm party lights, cheerful mood, {KEEP}"),
    ]),
    ("traditional", "Traditional transformation", "🪔", [
        ("Traditional festive look", f"Respectful, elegant transition to festive traditional styling with warm diya light, {KEEP}"),
    ]),
    ("fantasy", "Fantasy videos", "🧙", [
        ("Enchanted forest", f"Floating glowing particles, misty magical forest, slow camera orbit, {KEEP}"),
    ]),
    ("anime", "Anime videos", "🎌", [
        ("Anime wind scene", f"Anime-style animation, drifting clouds, wind-swept motion, vibrant colours, {KEEP}"),
    ]),
    ("3d-animation", "3D animation", "🧊", [
        ("3D toon motion", f"Playful 3D animated look, soft studio light, gentle bobbing camera, {KEEP}"),
    ]),
    ("emotional", "Emotional storytelling", "🥹", [
        ("Heartfelt memory", f"Slow, tender push-in, soft natural window light, nostalgic tone, {KEEP}"),
    ]),
    ("festival", "Festival videos", "🎆", [
        ("Festival of lights", f"Warm lanterns and sparkles, celebratory glow, slow zoom, {KEEP}"),
    ]),
]

PROVIDERS = [
    ("llm", "anthropic", False, "Script writing and photo analysis. Pay-per-use API; set ANTHROPIC_API_KEY."),
    ("image", "pollinations", False, "Free, no key, rate-limited. Check their terms before commercial use."),
    ("image", "replicate", True, "Paid per image. Needs REPLICATE_IMAGE_MODEL."),
    ("video", "replicate", True, "Paid per video. Needs REPLICATE_API_TOKEN and model names. Identity preservation is NOT guaranteed."),
    ("tts", "azure", False, "Azure AI Speech: official API, commercial use permitted, has a monthly free allowance (check current limits)."),
    ("tts", "edge", False, "edge-tts: free but unofficial endpoint. Good for testing; not recommended for commercial use."),
    ("avatar", "replicate", True, "Talking-avatar model via Replicate. Paid. Requires user permission for face/voice."),
]


class Command(BaseCommand):
    help = "Seed starter categories, templates, provider notes and a welcome announcement."

    def handle(self, *args, **options):
        for order, (slug, name, icon, templates) in enumerate(CATEGORIES):
            cat, _ = TrendingCategory.objects.get_or_create(slug=slug, defaults={"name": name, "icon": icon, "order": order})
            for title, prompt in templates:
                VideoTemplate.objects.get_or_create(
                    title=title, category=cat, defaults={"prompt": prompt, "description": f"Curated {name.lower()} style"}
                )
        for kind, provider, pay, notes in PROVIDERS:
            ProviderSetting.objects.get_or_create(kind=kind, provider=provider, defaults={"requires_payment": pay, "notes": notes})
        VideoTemplate.objects.filter(title__in=["Punchy reel intro", "Golden hour dolly", "Birthday celebration"]).update(is_featured=True)
        Announcement.objects.get_or_create(
            title="Welcome to VASU AI STUDIO",
            defaults={"message": "Templates are curated by the team and are not live trend data. DEMO mode creates simulated clips."},
        )
        self.stdout.write("Seed data ready.")
