import json
import os
import shutil

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from ai_services import registry
from lic_studio.constants import CATEGORIES as LIC_CATEGORIES
from video_generator.handlers import IMAGE_STYLES
from video_generator.models import Asset, GenerationJob, TrendingCategory, VideoTemplate

from .files import serve_file

TOOLS = [
    ("Photo to Video", "Bring photos to life with motion.", "photo_to_video", "image"),
    ("Text to Video", "Describe a scene and generate a clip.", "text_to_video", "film"),
    ("Trending Videos", "Admin-curated styles for reels and festivals.", "trending", "flame"),
    ("AI Image Generator", "Create images and use them as references.", "image_generator", "sparkles"),
    ("Talking Photo", "Make an authorised portrait speak.", "avatar", "user"),
    ("LIC Business Studio", "Telugu / English promotional and awareness videos.", "lic_list", "shield"),
    ("AI Script Writer", "Scripts, scenes, prompts and subtitles.", "script_writer", "pen"),
    ("AI Voice Studio", "Telugu and English voiceovers.", "voice_studio", "mic"),
    ("Video Editor", "Arrange scenes, voice, music and subtitles.", "editor", "scissors"),
]


def _sample_videos():
    folder = settings.BASE_DIR / "static" / "samples"
    names = sorted(f for f in os.listdir(folder) if f.endswith(".mp4")) if folder.exists() else []
    return [{"name": n.replace(".mp4", "").replace("_", " ").title(), "path": f"samples/{n}"} for n in names]


def home(request):
    if not request.user.is_authenticated:
        return render(request, "studio/landing.html", {"samples": _sample_videos()})
    mine = Asset.objects.filter(user=request.user)
    stats = {
        "videos": mine.filter(kind="video").count(),
        "images": mine.filter(kind="image").count(),
        "scripts": mine.filter(kind="script").count(),
        "audio": mine.filter(kind="audio").count(),
    }
    return render(request, "studio/home.html", {
        "tools": TOOLS, "stats": stats, "recent": mine.exclude(kind__in=("logo", "music"))[:8],
        "featured": VideoTemplate.objects.filter(is_active=True, is_featured=True)[:6], "samples": _sample_videos(),
    })


@login_required
def photo_to_video(request):
    template = VideoTemplate.objects.filter(pk=request.GET.get("template") or 0, is_active=True).first()
    preload = []
    pre = Asset.objects.filter(user=request.user, kind="image", pk=request.GET.get("asset") or 0).first()
    if pre:
        preload.append({"id": pre.id, "url": pre.url, "title": pre.title})
    return render(request, "studio/photo_to_video.html", {
        "templates": VideoTemplate.objects.filter(is_active=True), "chosen": template, "preload": json.dumps(preload),
    })


@login_required
def text_to_video(request):
    return render(request, "studio/text_to_video.html", {"templates": VideoTemplate.objects.filter(is_active=True)})


@login_required
def trending(request):
    cats = TrendingCategory.objects.filter(is_active=True).prefetch_related("templates")
    return render(request, "studio/trending.html", {"categories": cats, "latest": VideoTemplate.objects.order_by("-updated_at").first()})


@login_required
def templates_page(request):
    qs = VideoTemplate.objects.filter(is_active=True).select_related("category")
    slug = request.GET.get("category")
    if slug:
        qs = qs.filter(category__slug=slug)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(title__icontains=q)
    return render(request, "studio/templates.html", {
        "templates": qs, "categories": TrendingCategory.objects.filter(is_active=True), "active": slug, "q": q,
    })


@login_required
def image_generator(request):
    return render(request, "studio/image_generator.html", {"styles": list(IMAGE_STYLES.keys())})


@login_required
def avatar(request):
    return render(request, "studio/avatar.html")


@login_required
def script_writer(request):
    general = ["Marketing promo", "Education", "Awareness", "Personal story", "Festival greeting", "Product explainer"]
    return render(request, "studio/script_writer.html", {"categories": general + [label for _, label in LIC_CATEGORIES]})


@login_required
def voice_studio(request):
    return render(request, "studio/voice_studio.html")


@login_required
def editor(request):
    mine = Asset.objects.filter(user=request.user)
    return render(request, "studio/editor.html", {
        "videos": mine.filter(kind="video")[:60], "voices": mine.filter(kind="audio")[:30], "musics": mine.filter(kind="music")[:30],
    })


@login_required
def creations(request):
    tab = request.GET.get("tab", "videos")
    kinds = {"videos": ["video"], "images": ["image", "logo"], "scripts": ["script"], "audio": ["audio", "music"]}.get(tab, ["video"])
    return render(request, "studio/creations.html", {
        "tab": tab, "assets": Asset.objects.filter(user=request.user, kind__in=kinds)[:100],
        "jobs": GenerationJob.objects.filter(user=request.user)[:15],
    })


@login_required
def settings_page(request):
    return render(request, "studio/settings.html", {
        "caps": registry.capabilities(), "daily_limit": settings.DAILY_JOB_LIMIT,
        "max_image": settings.MAX_IMAGE_UPLOAD_MB, "max_audio": settings.MAX_AUDIO_UPLOAD_MB,
    })


# ---------------------------------------------------------------- private files
@login_required
def asset_file(request, pk):
    asset = get_object_or_404(Asset, pk=pk, user=request.user)  # 404 (not 403) for other people's files
    if not asset.file:
        return HttpResponse(status=404)
    ext = os.path.splitext(asset.file.name)[1]
    name = (asset.title or f"vasu-{asset.pk}").replace('"', "").replace("\n", " ")[:80] + ext
    safe = "".join(c if (c.isalnum() or c in " ._-") else "_" for c in name) or f"vasu-{asset.pk}{ext}"
    return serve_file(request, asset.file.path, safe, download=request.GET.get("download") == "1")


@login_required
def asset_text(request, pk):
    asset = get_object_or_404(Asset, pk=pk, user=request.user, kind="script")
    resp = HttpResponse(asset.text, content_type="text/plain; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="script.txt"'
    return resp


# ---------------------------------------------------------------- custom admin overview
@staff_member_required
def manage_overview(request):
    User = get_user_model()
    jobs = dict(GenerationJob.objects.values_list("status").annotate(n=Count("id")))
    usage = shutil.disk_usage(settings.MEDIA_ROOT if os.path.isdir(settings.MEDIA_ROOT) else settings.BASE_DIR)
    top = (Asset.objects.values("user__username").annotate(total=Sum("size"), n=Count("id")).order_by("-total")[:10])
    return render(request, "studio/manage.html", {
        "users": User.objects.count(), "jobs": jobs, "failed": GenerationJob.objects.filter(status="failed").select_related("user")[:15],
        "assets": Asset.objects.count(), "stored_mb": round((Asset.objects.aggregate(t=Sum("size"))["t"] or 0) / 1048576, 1),
        "disk_free_gb": round(usage.free / 1e9, 1), "disk_total_gb": round(usage.total / 1e9, 1), "top": top,
        "caps": registry.capabilities(),
    })
