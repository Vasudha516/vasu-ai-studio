"""JSON API used by the page JavaScript. Every view is login-protected and only touches the caller's own data."""
import json
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from rest_framework import generics

from ai_services import llm
from ai_services.base import ProviderError
from ai_services.media_tools import ASPECTS
from config.ratelimit import rate_limit_json
from video_generator.models import Asset, GenerationJob, VideoTemplate
from video_generator.services import QuotaExceeded, create_job, owned_asset

from .serializers import AssetSerializer, JobSerializer
from .uploads import UploadError, save_audio_upload, save_image_upload

LANGS = ("en", "te")
GENDERS = ("female", "male")


def err(message, status=400):
    return JsonResponse({"error": message}, status=status)


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return err("Please log in again.", 401)
        return view(request, *args, **kwargs)

    return wrapper


def body(request):
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def truthy(v):
    return v is True or str(v).lower() in ("true", "1", "on", "yes")


def aspect_of(data):
    a = data.get("aspect", "9:16")
    return a if a in ASPECTS else "9:16"


def text_of(data, key, max_len, required=False, label=None):
    value = str(data.get(key, "") or "").strip()
    if required and not value:
        raise ValueError(f"Please fill in: {label or key}.")
    return value[:max_len]


def asset_json(a):
    return {"id": a.id, "kind": a.kind, "title": a.title, "url": a.url, "download_url": a.download_url, "is_demo": a.is_demo}


def make_job(request, kind, params):
    try:
        job = create_job(request.user, kind, params)
    except QuotaExceeded as exc:
        return err(str(exc), 429)
    return JsonResponse({"job_id": job.pk})


# -------------------------------------------------------------- uploads
@require_POST
@api_login_required
@rate_limit_json("upload", limit=40, window=60)
def upload_image(request):
    f = request.FILES.get("file")
    if not f:
        return err("No file was sent.")
    try:
        asset = save_image_upload(request.user, f, kind=request.POST.get("kind", "image"), consent=truthy(request.POST.get("consent")))
    except UploadError as exc:
        return err(str(exc))
    return JsonResponse(asset_json(asset))


@require_POST
@api_login_required
@rate_limit_json("upload", limit=40, window=60)
def upload_audio(request):
    f = request.FILES.get("file")
    if not f:
        return err("No file was sent.")
    try:
        asset = save_audio_upload(request.user, f, consent=truthy(request.POST.get("consent")))
    except UploadError as exc:
        return err(str(exc))
    return JsonResponse(asset_json(asset))


# -------------------------------------------------------------- analysis
@require_POST
@api_login_required
@rate_limit_json("analyze", limit=10, window=60)
def analyze_image(request):
    asset = owned_asset(request.user, body(request).get("asset_id"), ["image"])
    if not asset:
        return err("Photo not found.", 404)
    names = list(VideoTemplate.objects.filter(is_active=True, category__isnull=False).values_list("category__name", flat=True).distinct()[:12])
    try:
        return JsonResponse(llm.analyze_image(asset.file.path, names))
    except ProviderError as exc:
        return err(str(exc), 502)


# -------------------------------------------------------------- job creation
def _owned_ids(request, raw, kinds, limit):
    ids = []
    for i in (raw or [])[:limit]:
        a = owned_asset(request.user, i, kinds)
        if a:
            ids.append(a.pk)
    return ids


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_photo_video(request):
    d = body(request)
    ids = _owned_ids(request, d.get("asset_ids"), ["image"], 10)
    if not ids:
        return err("Please upload at least one photo.")
    return make_job(request, "photo_video", {"asset_ids": ids, "prompt": text_of(d, "prompt", 800), "aspect": aspect_of(d), "title": text_of(d, "title", 100)})


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_text_video(request):
    d = body(request)
    try:
        prompt = text_of(d, "prompt", 800, required=True, label="video description")
    except ValueError as exc:
        return err(str(exc))
    return make_job(request, "text_video", {"prompt": prompt, "aspect": aspect_of(d)})


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_image(request):
    d = body(request)
    try:
        prompt = text_of(d, "prompt", 600, required=True, label="image description")
    except ValueError as exc:
        return err(str(exc))
    return make_job(request, "image", {"prompt": prompt, "style": text_of(d, "style", 30), "aspect": aspect_of(d)})


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_tts(request):
    d = body(request)
    try:
        text = text_of(d, "text", 5000, required=True, label="text")
    except ValueError as exc:
        return err(str(exc))
    lang = d.get("language") if d.get("language") in LANGS else "en"
    gender = d.get("gender") if d.get("gender") in GENDERS else "female"
    try:
        speed = min(1.5, max(0.6, float(d.get("speed", 1.0))))
    except (TypeError, ValueError):
        speed = 1.0
    return make_job(request, "tts", {"text": text, "language": lang, "gender": gender, "speed": speed})


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_avatar(request):
    d = body(request)
    if not truthy(d.get("authorization")):
        return err("You must confirm that the person in the photo has authorised this use of their face and voice.")
    photo = owned_asset(request.user, d.get("asset_id"), ["image"])
    if not photo:
        return err("Please upload a portrait photo.")
    try:
        script = text_of(d, "script", 1500, required=True, label="script")
    except ValueError as exc:
        return err(str(exc))
    lang = d.get("language") if d.get("language") in LANGS else "en"
    gender = d.get("gender") if d.get("gender") in GENDERS else "female"
    return make_job(request, "avatar", {"asset_id": photo.pk, "script": script, "language": lang, "gender": gender,
                                        "authorization": True, "aspect": aspect_of(d)})


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=20, window=60)
def job_script(request):
    d = body(request)
    try:
        topic = text_of(d, "topic", 600, required=True, label="topic")
        duration = min(420, max(15, int(d.get("duration_seconds") or 30)))
    except (ValueError, TypeError) as exc:
        return err(str(exc) if isinstance(exc, ValueError) and "Please" in str(exc) else "Please enter a valid duration.")
    params = {
        "topic": topic, "category": text_of(d, "category", 60), "language": d.get("language") if d.get("language") in LANGS else "en",
        "duration_seconds": duration, "audience": text_of(d, "audience", 160), "tone": text_of(d, "tone", 80),
        "cta": text_of(d, "cta", 200), "source_material": text_of(d, "source_material", 6000),
    }
    return make_job(request, "script", params)


@require_POST
@api_login_required
@rate_limit_json("jobs", limit=10, window=60)
def job_editor_export(request):
    d = body(request)
    clip_ids = _owned_ids(request, d.get("clip_asset_ids"), ["video"], 40)
    if not clip_ids:
        return err("Add at least one clip to the timeline.")
    voice = owned_asset(request.user, d.get("voice_asset_id"), ["audio"]) if d.get("voice_asset_id") else None
    music = owned_asset(request.user, d.get("music_asset_id"), ["music"]) if d.get("music_asset_id") else None
    subs = [str(s)[:300] for s in (d.get("subtitles") or [])][:40]
    return make_job(request, "editor_export", {
        "clip_asset_ids": clip_ids, "voice_asset_id": voice.pk if voice else None, "music_asset_id": music.pk if music else None,
        "aspect": aspect_of(d), "transition": "none" if d.get("transition") == "none" else "fade", "subtitles": subs,
        "intro_text": text_of(d, "intro_text", 140), "outro_text": text_of(d, "outro_text", 140),
        "language": d.get("language") if d.get("language") in LANGS else "en", "title": text_of(d, "title", 100),
    })


# -------------------------------------------------------------- reading / deleting
class JobDetailView(generics.RetrieveAPIView):
    serializer_class = JobSerializer

    def get_queryset(self):
        return GenerationJob.objects.filter(user=self.request.user).select_related("result_asset")


class AssetListView(generics.ListAPIView):
    serializer_class = AssetSerializer

    def get_queryset(self):
        qs = Asset.objects.filter(user=self.request.user)
        kind = self.request.query_params.get("kind")
        if kind:
            qs = qs.filter(kind__in=kind.split(","))
        return qs[:200]


@require_POST
@api_login_required
def asset_delete(request, pk):
    asset = owned_asset(request.user, pk)
    if not asset:
        return err("Not found.", 404)
    asset.delete()
    return JsonResponse({"ok": True})
