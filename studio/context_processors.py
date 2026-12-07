from ai_services import registry

NAV_ITEMS = [
    {"label": "Home", "url": "home", "icon": "home"},
    {"label": "Photo to Video", "url": "photo_to_video", "icon": "image"},
    {"label": "Text to Video", "url": "text_to_video", "icon": "film"},
    {"label": "Trending Videos", "url": "trending", "icon": "flame"},
    {"label": "AI Image Generator", "url": "image_generator", "icon": "sparkles"},
    {"label": "Talking Photo", "url": "avatar", "icon": "user"},
    {"label": "LIC Business Studio", "url": "lic_list", "icon": "shield"},
    {"label": "AI Script Writer", "url": "script_writer", "icon": "pen"},
    {"label": "AI Voice Studio", "url": "voice_studio", "icon": "mic"},
    {"label": "Video Editor", "url": "editor", "icon": "scissors"},
    {"label": "My Creations", "url": "creations", "icon": "folder"},
    {"label": "Templates", "url": "templates_page", "icon": "grid"},
    {"label": "Settings", "url": "settings_page", "icon": "gear"},
    {"label": "Profile", "url": "profile", "icon": "user"},
]


def vasu(request):
    from video_generator.models import Announcement

    ctx = {"nav_items": NAV_ITEMS, "ai_mode": registry.mode_label(), "ai_is_real": registry.is_real(), "announcements": []}
    if getattr(request, "user", None) and request.user.is_authenticated:
        ctx["announcements"] = list(Announcement.objects.filter(is_active=True)[:2])
    return ctx
