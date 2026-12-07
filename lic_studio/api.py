"""LIC Studio JSON API. Every lookup is scoped to request.user, so other users' projects are always 404."""
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_POST

from ai_services import registry
from config.ratelimit import rate_limit_json
from studio.api import api_login_required, asset_json, body, err, truthy
from studio.uploads import UploadError, save_audio_upload, save_image_upload
from video_generator.services import QuotaExceeded, create_job

from .compliance import flag_claims, review_note
from .constants import CATEGORIES, LENGTHS
from .models import LicProject, LicScene

EDITABLE_TEXT = {
    "title": 140, "topic": 4000, "audience": 160, "tone": 80, "source_material": 8000, "agent_name": 100,
    "phone": 40, "cta": 200, "intro_text": 140, "disclaimer": 240,
}


def _project(request, pk):
    return get_object_or_404(LicProject, pk=pk, user=request.user)


def _url(asset):
    return asset.url if asset and asset.file else ""


def _scene_json(s):
    return {
        "id": s.id, "order": s.order, "narration": s.narration, "subtitle": s.subtitle, "visual_prompt": s.visual_prompt,
        "needs_review": s.needs_review, "review_notes": s.review_notes,
        "clip_status": s.clip_status, "audio_status": s.audio_status, "clip_error": s.clip_error, "audio_error": s.audio_error,
        "clip_url": _url(s.clip), "audio_url": _url(s.audio), "clip_demo": bool(s.clip and s.clip.is_demo),
    }


def _state(project):
    scenes = list(project.scenes.select_related("clip", "audio"))
    busy = (
        project.script_status in ("queued", "running") or project.merge_status in ("queued", "running")
        or any(s.clip_status in ("queued", "running") or s.audio_status in ("queued", "running") for s in scenes)
    )
    return {
        "id": project.id, "title": project.title, "category": project.category, "language": project.language,
        "aspect": project.aspect, "duration_seconds": project.duration_seconds, "voice_gender": project.voice_gender,
        "voice_speed": project.voice_speed, "topic": project.topic, "audience": project.audience, "tone": project.tone,
        "source_material": project.source_material, "agent_name": project.agent_name, "phone": project.phone,
        "cta": project.cta, "intro_text": project.intro_text, "disclaimer": project.disclaimer,
        "transition": project.transition, "subtitles": project.subtitles,
        "photo_authorized": project.photo_authorized, "logo_authorized": project.logo_authorized,
        "photo_url": _url(project.agent_photo), "logo_url": _url(project.logo), "music_title": project.music.title if project.music else "",
        "script_status": project.script_status, "script_error": project.script_error,
        "merge_status": project.merge_status, "merge_error": project.merge_error,
        "final": asset_json(project.final_video) if project.final_video and project.final_video.file else None,
        "scenes": [_scene_json(s) for s in scenes], "busy": busy,
        "ai": {"label": registry.mode_label(), "real": registry.is_real()},
    }


@require_GET
@api_login_required
def state(request, pk):
    return JsonResponse(_state(_project(request, pk)))


@require_POST
@api_login_required
@rate_limit_json("lic_save", limit=60, window=60)
def save(request, pk):
    project = _project(request, pk)
    d = body(request)
    for field, limit in EDITABLE_TEXT.items():
        if field in d:
            setattr(project, field, str(d[field] or "").strip()[:limit])
    if d.get("category") in {c for c, _ in CATEGORIES}:
        project.category = d["category"]
    if d.get("language") in ("te", "en"):
        project.language = d["language"]
    if d.get("aspect") in ("9:16", "16:9", "1:1"):
        project.aspect = d["aspect"]
    try:
        if int(d.get("duration_seconds", 0)) in {n for n, _ in LENGTHS}:
            project.duration_seconds = int(d["duration_seconds"])
    except (TypeError, ValueError):
        pass
    if d.get("voice_gender") in ("male", "female"):
        project.voice_gender = d["voice_gender"]
    try:
        if "voice_speed" in d:
            project.voice_speed = min(1.5, max(0.6, float(d["voice_speed"])))
    except (TypeError, ValueError):
        pass
    if d.get("transition") in ("fade", "none"):
        project.transition = d["transition"]
    if "subtitles" in d:
        project.subtitles = truthy(d["subtitles"])
    if not project.title:
        project.title = "Untitled LIC video"
    project.save()
    return JsonResponse(_state(project))


@require_POST
@api_login_required
@rate_limit_json("upload", limit=40, window=60)
def upload(request, pk):
    project = _project(request, pk)
    which = request.POST.get("which")
    f = request.FILES.get("file")
    if which not in ("photo", "logo", "music") or not f:
        return err("Please choose a file.")
    consent = truthy(request.POST.get("consent"))
    try:
        if which == "photo":
            if not consent:
                return err("Please confirm this is the agent's own photo, or that you have permission to use it.")
            project.agent_photo = save_image_upload(request.user, f, kind="image", consent=True)
            project.photo_authorized = True
        elif which == "logo":
            if not consent:
                return err("Please confirm you are authorised to use this logo or brand asset.")
            project.logo = save_image_upload(request.user, f, kind="logo", consent=True)
            project.logo_authorized = True
        else:
            project.music = save_audio_upload(request.user, f, consent=consent)
    except UploadError as exc:
        return err(str(exc))
    project.save()
    return JsonResponse(_state(project))


def _make_job(request, kind, params, on_fail=None):
    try:
        return create_job(request.user, kind, params), None
    except QuotaExceeded as exc:
        if on_fail:
            on_fail()
        return None, err(str(exc), 429)


@require_POST
@api_login_required
@rate_limit_json("lic_job", limit=30, window=60)
def script(request, pk):
    project = _project(request, pk)
    if not (project.topic or project.title).strip():
        return err("Please enter the video topic first (Step 3).")
    project.script_status, project.script_error = "queued", ""
    project.save(update_fields=["script_status", "script_error"])

    def reset():
        project.script_status = ""
        project.save(update_fields=["script_status"])

    job, failure = _make_job(request, "lic_script", {"project_id": project.pk}, reset)
    return failure or JsonResponse({"job_id": job.pk})


@require_POST
@api_login_required
def scenes(request, pk):
    """Save edited scenes. Body: {"scenes":[{"id"?,"narration","subtitle","visual_prompt"}], "delete_ids":[...]}"""
    project = _project(request, pk)
    d = body(request)
    with transaction.atomic():
        if isinstance(d.get("delete_ids"), list):
            project.scenes.filter(pk__in=[i for i in d["delete_ids"] if isinstance(i, int)]).delete()
        existing = {s.id: s for s in project.scenes.all()}
        for order, raw in enumerate((d.get("scenes") or [])[:60]):
            if not isinstance(raw, dict):
                continue
            scene = existing.get(raw.get("id")) or LicScene(project=project)
            text_changed = scene.pk is None or scene.narration != str(raw.get("narration", scene.narration))
            scene.order = order
            scene.narration = str(raw.get("narration", scene.narration))[:1500]
            scene.subtitle = str(raw.get("subtitle", scene.subtitle))[:400]
            scene.visual_prompt = str(raw.get("visual_prompt", scene.visual_prompt))[:800]
            flags = flag_claims(scene.narration + " " + scene.subtitle, project.source_material)
            scene.needs_review, scene.review_notes = bool(flags), review_note(flags)
            if text_changed and scene.audio_id:
                scene.audio, scene.audio_status = None, ""  # narration changed: old voice no longer matches
            scene.save()
    return JsonResponse(_state(project))


def _scene(request, pk, sid):
    project = _project(request, pk)
    return project, get_object_or_404(LicScene, pk=sid, project=project)


@require_POST
@api_login_required
@rate_limit_json("lic_job", limit=30, window=60)
def scene_clip(request, pk, sid):
    project, scene = _scene(request, pk, sid)
    scene.clip_status, scene.clip_error = "queued", ""
    scene.save(update_fields=["clip_status", "clip_error"])

    def reset():
        scene.clip_status = ""
        scene.save(update_fields=["clip_status"])

    job, failure = _make_job(request, "lic_clip", {"scene_id": scene.pk}, reset)
    return failure or JsonResponse({"job_id": job.pk})


@require_POST
@api_login_required
@rate_limit_json("lic_job", limit=30, window=60)
def scene_audio(request, pk, sid):
    project, scene = _scene(request, pk, sid)
    scene.audio_status, scene.audio_error = "queued", ""
    scene.save(update_fields=["audio_status", "audio_error"])

    def reset():
        scene.audio_status = ""
        scene.save(update_fields=["audio_status"])

    job, failure = _make_job(request, "lic_audio", {"scene_id": scene.pk}, reset)
    return failure or JsonResponse({"job_id": job.pk})


@require_POST
@api_login_required
@rate_limit_json("lic_all", limit=5, window=60)
def generate_all(request, pk):
    """Queue missing clips and voices for every scene. Stops cleanly when the daily limit is reached."""
    project = _project(request, pk)
    queued, stopped = 0, False
    for scene in project.scenes.all():
        for kind, field, status_field in (("lic_clip", "clip", "clip_status"), ("lic_audio", "audio", "audio_status")):
            if getattr(scene, field + "_id") or getattr(scene, status_field) in ("queued", "running"):
                continue
            setattr(scene, status_field, "queued")
            scene.save(update_fields=[status_field])
            job, failure = _make_job(request, kind, {"scene_id": scene.pk}, lambda s=scene, f=status_field: (setattr(s, f, ""), s.save(update_fields=[f])))
            if failure:
                stopped = True
                break
            queued += 1
        if stopped:
            break
    msg = f"Queued {queued} task(s)." + (" Daily limit reached; continue tomorrow." if stopped else "")
    return JsonResponse({"queued": queued, "stopped": stopped, "message": msg})


@require_POST
@api_login_required
@rate_limit_json("lic_job", limit=10, window=60)
def merge(request, pk):
    project = _project(request, pk)
    if project.logo_id and not project.logo_authorized:
        return err("Please confirm you are authorised to use the logo, or remove it.")
    project.merge_status, project.merge_error = "queued", ""
    project.save(update_fields=["merge_status", "merge_error"])

    def reset():
        project.merge_status = ""
        project.save(update_fields=["merge_status"])

    job, failure = _make_job(request, "lic_merge", {"project_id": project.pk}, reset)
    return failure or JsonResponse({"job_id": job.pk})
