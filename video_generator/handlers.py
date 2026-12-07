"""Job handlers. Each takes (job, tmpdir) and returns the result Asset (or None).

Demo mode never calls a paid video provider: it builds a clip from the user's own photo with a
visible "DEMO" banner. Real mode calls the configured provider and fails loudly if it is not configured.
"""
import os

from ai_services import llm, media_tools, prompts, registry
from ai_services.base import ProviderError
from ai_services.media_tools import ASPECTS

from .services import owned_asset, save_asset

IMAGE_STYLES = {
    "photorealistic": "photorealistic, natural light, high detail",
    "cinematic": "cinematic film still, dramatic lighting, shallow depth of field",
    "anime": "anime illustration, vibrant colours, clean line art",
    "3d": "3D animated movie style, soft studio lighting, detailed render",
    "watercolor": "watercolor painting, soft washes, paper texture",
    "fantasy": "fantasy concept art, magical atmosphere, rich colours",
    "festival": "festive celebration, warm lights, vibrant traditional decor",
    "corporate": "clean professional corporate photography, bright office, natural light",
}


def set_progress(job, pct, message=None):
    job.progress = max(0, min(99, int(pct)))
    if message:
        job.message = message[:240]
    job.save(update_fields=["progress", "message", "updated_at"])


def _aspect(params):
    a = params.get("aspect", "9:16")
    return a if a in ASPECTS else "9:16"


def _set_provider(job, provider):
    job.is_demo = provider is None or getattr(provider, "is_demo", False)
    job.provider = "demo" if provider is None else provider.name
    job.save(update_fields=["is_demo", "provider"])


def _write(path, data):
    with open(path, "wb") as fh:
        fh.write(data)
    return path


def _clip_from_photo(job, provider, photo_path, prompt, aspect, tmp, tag, seconds=5):
    size = ASPECTS[aspect]
    if provider is None:  # DEMO: Ken-Burns clip with banner, clearly not AI generated
        png = media_tools.fit_image(photo_path, os.path.join(tmp, f"{tag}.png"), size, banner="DEMO - simulated, not AI generated")
        return media_tools.image_to_clip(png, os.path.join(tmp, f"{tag}.mp4"), size, seconds=seconds)
    data = provider.image_to_video(photo_path, prompt, aspect, seconds)
    return _write(os.path.join(tmp, f"{tag}_raw.mp4"), data)


# ---------------------------------------------------------------- personal studio
def handle_photo_video(job, tmp):
    p = job.params
    assets = [a for a in (owned_asset(job.user, i, ["image"]) for i in p.get("asset_ids", [])) if a]
    if not assets:
        raise ProviderError("Your photos could not be found. Please upload them again.")
    aspect, prompt = _aspect(p), (p.get("prompt") or "gentle camera movement, soft cinematic light").strip()
    provider = registry.get_video_provider()
    _set_provider(job, provider)
    clips = []
    for i, a in enumerate(assets):
        set_progress(job, 5 + 80 * i / len(assets), f"Creating video {i + 1} of {len(assets)}…")
        clips.append(_clip_from_photo(job, provider, a.file.path, prompt, aspect, tmp, f"p{i}"))
    if len(clips) == 1:
        final = clips[0]
    else:
        set_progress(job, 88, "Joining clips…")
        final = os.path.join(tmp, "final.mp4")
        media_tools.compose([{"clip": c} for c in clips], final, os.path.join(tmp, "w"), aspect=aspect,
                            transition="fade", subtitles=False)
    title = (p.get("title") or "Photo video")[:120] + (" (DEMO)" if job.is_demo else "")
    return save_asset(job.user, "video", path=final, ext="mp4", title=title, is_demo=job.is_demo,
                      data={"prompt": prompt, "aspect": aspect, "provider": job.provider})


def handle_text_video(job, tmp):
    p = job.params
    prompt = (p.get("prompt") or "").strip()
    if not prompt:
        raise ProviderError("Please describe the video you want.")
    aspect, size = _aspect(p), ASPECTS[_aspect(p)]
    provider = registry.get_video_provider()
    _set_provider(job, provider)
    set_progress(job, 15, "Creating your video…")
    if provider is None:
        png = media_tools.text_card(os.path.join(tmp, "t.png"), size, "DEMO VIDEO", prompt[:200], footer="Simulated - not AI generated")
        clip = media_tools.image_to_clip(png, os.path.join(tmp, "t.mp4"), size, seconds=5)
    else:
        clip = _write(os.path.join(tmp, "t_raw.mp4"), provider.text_to_video(prompt, aspect, 5))
    title = prompt[:60] + (" (DEMO)" if job.is_demo else "")
    return save_asset(job.user, "video", path=clip, ext="mp4", title=title, is_demo=job.is_demo,
                      data={"prompt": prompt, "aspect": aspect, "provider": job.provider})


def handle_image(job, tmp):
    p = job.params
    prompt = (p.get("prompt") or "").strip()
    if not prompt:
        raise ProviderError("Please describe the image you want.")
    style = IMAGE_STYLES.get(p.get("style"), "")
    provider = registry.get_image_provider()
    _set_provider(job, provider)
    set_progress(job, 20, "Generating image…")
    data, ext = provider.generate(f"{prompt}, {style}" if style else prompt, _aspect(p))
    return save_asset(job.user, "image", content=data, ext=ext, title=prompt[:100] + (" (DEMO)" if job.is_demo else ""),
                      is_demo=job.is_demo, consent=True, data={"prompt": prompt, "style": p.get("style", "")})


def handle_tts(job, tmp):
    p = job.params
    text = (p.get("text") or "").strip()
    if not text:
        raise ProviderError("Please enter some text to speak.")
    if len(text) > 5000:
        raise ProviderError("Please keep the text under 5000 characters per voiceover.")
    provider = registry.get_tts_provider()
    _set_provider(job, provider)
    set_progress(job, 30, "Generating voice…")
    audio = provider.synthesize(text, p.get("language", "en"), p.get("gender", "female"), p.get("speed", 1.0))
    return save_asset(job.user, "audio", content=audio, ext=provider.ext, title=text[:60] + (" (DEMO beep)" if job.is_demo else ""),
                      is_demo=job.is_demo, data={"language": p.get("language"), "gender": p.get("gender")})


def handle_avatar(job, tmp):
    p = job.params
    photo = owned_asset(job.user, p.get("asset_id"), ["image"])
    if not photo:
        raise ProviderError("Portrait not found. Please upload it again.")
    if not p.get("authorization"):
        raise ProviderError("Permission for realistic face and voice use was not confirmed.")
    script = (p.get("script") or "").strip()
    if not script:
        raise ProviderError("Please enter the script to speak.")
    aspect = _aspect(p)
    size = ASPECTS[aspect]
    video_provider = registry.get_video_provider()
    tts = registry.get_tts_provider()
    _set_provider(job, video_provider)
    set_progress(job, 15, "Generating voice…")
    audio_bytes = tts.synthesize(script, p.get("language", "en"), p.get("gender", "female"), p.get("speed", 1.0))
    audio_path = _write(os.path.join(tmp, f"voice.{tts.ext}"), audio_bytes)
    set_progress(job, 40, "Animating portrait…")
    if video_provider is None:  # DEMO: still portrait + placeholder beep. NOT a talking avatar.
        png = media_tools.fit_image(photo.file.path, os.path.join(tmp, "a.png"), size, banner="DEMO - not a real talking avatar")
        clip = media_tools.image_to_clip(png, os.path.join(tmp, "a.mp4"), size, seconds=5)
        final, _ = media_tools.normalize_clip(clip, os.path.join(tmp, "a_final.mp4"), size, audio=audio_path)
    else:
        final = _write(os.path.join(tmp, "a_final.mp4"), video_provider.talking_avatar(photo.file.path, audio_path))
    return save_asset(job.user, "video", path=final, ext="mp4", title="Talking avatar" + (" (DEMO)" if job.is_demo else ""),
                      is_demo=job.is_demo, data={"authorization": True, "provider": job.provider})


def handle_script(job, tmp):
    p = dict(job.params)
    if not (p.get("topic") or "").strip():
        raise ProviderError("Please enter a topic.")
    set_progress(job, 20, "Writing your script…")
    script = llm.generate_script(p)
    job.provider = script.get("provider", "")[:40]
    job.save(update_fields=["provider"])
    return save_asset(job.user, "script", text=prompts.script_to_text(script), data=script, title=script["title"][:120])


# ---------------------------------------------------------------- LIC studio
def handle_lic_script(job, tmp):
    from lic_studio.models import LicProject
    from lic_studio.services import apply_script_to_project

    project = LicProject.objects.get(pk=job.params["project_id"], user=job.user)
    project.script_status = "running"
    project.save(update_fields=["script_status"])
    try:
        params = {
            "topic": project.topic or project.title, "category": project.get_category_display(),
            "language": project.language, "duration_seconds": project.duration_seconds,
            "audience": project.audience, "tone": project.tone, "cta": project.cta,
            "source_material": project.source_material, "lic_mode": True,
        }
        set_progress(job, 20, "Writing your script…")
        script = llm.generate_script(params)
        job.provider = script.get("provider", "")[:40]
        job.save(update_fields=["provider"])
        apply_script_to_project(project, script)
        return save_asset(job.user, "script", text=prompts.script_to_text(script), data=script, title=script["title"][:120])
    except Exception as exc:
        project.script_status = "failed"
        project.script_error = (str(exc) if isinstance(exc, ProviderError) else "Script generation failed.")[:240]
        project.save(update_fields=["script_status", "script_error"])
        raise


def _scene_job(kind):
    def decorator(fn):
        def wrapper(job, tmp):
            from lic_studio.models import LicScene

            scene = LicScene.objects.select_related("project").get(pk=job.params["scene_id"], project__user=job.user)
            status_f, err_f = f"{kind}_status", f"{kind}_error"
            setattr(scene, status_f, "running")
            setattr(scene, err_f, "")
            scene.save(update_fields=[status_f, err_f])
            try:
                asset = fn(job, tmp, scene)
                scene.refresh_from_db()
                setattr(scene, kind, asset)
                setattr(scene, status_f, "done")
                scene.save(update_fields=[kind, status_f])
                return asset
            except Exception as exc:
                scene.refresh_from_db()
                setattr(scene, status_f, "failed")
                setattr(scene, err_f, (str(exc) if isinstance(exc, ProviderError) else "Processing failed. Try again.")[:240])
                scene.save(update_fields=[status_f, err_f])
                raise

        return wrapper

    return decorator


@_scene_job("clip")
def handle_lic_clip(job, tmp, scene):
    project = scene.project
    photo = project.agent_photo
    if not photo or not photo.file:
        raise ProviderError("Please upload the agent photo first (Step 1).")
    if not project.photo_authorized:
        raise ProviderError("Please confirm you have permission to use the agent photo (Step 1).")
    provider = registry.get_video_provider()
    _set_provider(job, provider)
    prompt = (
        f"{scene.visual_prompt}. The same person as in the reference photo, keeping the same face, hairstyle and clothing "
        "in every scene. Professional, natural, realistic, no text or logos in the picture."
    )
    set_progress(job, 20, "Creating scene video…")
    clip = _clip_from_photo(job, provider, photo.file.path, prompt, project.aspect, tmp, "scene")
    return save_asset(job.user, "video", path=clip, ext="mp4", title=f"{project.title} - scene {scene.order + 1}",
                      is_demo=job.is_demo, data={"project": project.pk, "scene": scene.pk, "provider": job.provider})


@_scene_job("audio")
def handle_lic_audio(job, tmp, scene):
    project = scene.project
    if not scene.narration.strip():
        raise ProviderError("This scene has no narration text.")
    provider = registry.get_tts_provider()
    _set_provider(job, provider)
    set_progress(job, 30, "Generating voice…")
    audio = provider.synthesize(scene.narration, project.language, project.voice_gender, project.voice_speed)
    return save_asset(job.user, "audio", content=audio, ext=provider.ext, title=f"{project.title} - voice {scene.order + 1}",
                      is_demo=job.is_demo, data={"project": project.pk, "scene": scene.pk})


def handle_lic_merge(job, tmp):
    from lic_studio.models import LicProject

    project = LicProject.objects.get(pk=job.params["project_id"], user=job.user)
    project.merge_status, project.merge_error = "running", ""
    project.save(update_fields=["merge_status", "merge_error"])
    try:
        scenes = list(project.scenes.select_related("clip", "audio"))
        if not scenes:
            raise ProviderError("There are no scenes yet. Generate and edit the script first.")
        missing = [s.order + 1 for s in scenes if not (s.clip and s.clip.file)]
        if missing:
            raise ProviderError("These scenes still need a video clip: " + ", ".join(map(str, missing[:12])))
        items = [{"clip": s.clip.file.path, "audio": s.audio.file.path if s.audio and s.audio.file else None,
                  "subtitle": s.subtitle if project.subtitles else None} for s in scenes]
        logo = project.logo.file.path if project.logo and project.logo.file and project.logo_authorized else None
        music = project.music.file.path if project.music and project.music.file else None
        intro = {"title": project.intro_text or project.title, "subtitle": project.agent_name or None}
        footer = project.disclaimer or None
        outro = {"title": project.cta or ("Contact me" if project.language == "en" else "సంప్రదించండి"),
                 "subtitle": " · ".join(x for x in (project.agent_name, project.phone) if x), "footer": footer}
        out = os.path.join(tmp, "final.mp4")

        def progress(done, total):
            set_progress(job, 5 + 90 * done / max(1, total), f"Merging scene {done} of {total}…")

        result = media_tools.compose(items, out, os.path.join(tmp, "w"), aspect=project.aspect, transition=project.transition,
                                     intro=intro, outro=outro, logo=logo, music=music, subtitles=project.subtitles,
                                     language=project.language, progress=progress)
        any_demo = any(s.clip.is_demo for s in scenes)
        asset = save_asset(job.user, "video", path=out, ext="mp4", title=project.title + (" (DEMO)" if any_demo else ""),
                           is_demo=any_demo, data={"project": project.pk, "warnings": result["warnings"], "seconds": result["duration"]})
        job.is_demo = any_demo
        job.save(update_fields=["is_demo"])
        project.final_video, project.merge_status = asset, "done"
        project.save(update_fields=["final_video", "merge_status"])
        return asset
    except Exception as exc:
        project.merge_status = "failed"
        project.merge_error = (str(exc) if isinstance(exc, ProviderError) else "Merging failed. Please try again.")[:240]
        project.save(update_fields=["merge_status", "merge_error"])
        raise


# ---------------------------------------------------------------- editor
def handle_editor_export(job, tmp):
    p = job.params
    clips = [a for a in (owned_asset(job.user, i, ["video"]) for i in p.get("clip_asset_ids", [])) if a]
    if not clips:
        raise ProviderError("Add at least one clip to the timeline.")
    subs = p.get("subtitles") or []
    items = [{"clip": a.file.path, "audio": None, "subtitle": subs[i] if i < len(subs) else None} for i, a in enumerate(clips)]
    voice = owned_asset(job.user, p.get("voice_asset_id"), ["audio"]) if p.get("voice_asset_id") else None
    music = owned_asset(job.user, p.get("music_asset_id"), ["music"]) if p.get("music_asset_id") else None
    intro = {"title": p["intro_text"]} if p.get("intro_text") else None
    outro = {"title": p["outro_text"]} if p.get("outro_text") else None
    aspect = _aspect(p)
    out = os.path.join(tmp, "export.mp4")

    def progress(done, total):
        set_progress(job, 5 + 85 * done / max(1, total), f"Processing {done} of {total}…")

    result = media_tools.compose(items, out, os.path.join(tmp, "w"), aspect=aspect, transition=p.get("transition", "fade"),
                                 intro=intro, outro=outro, music=music.file.path if music else None,
                                 voiceover=voice.file.path if voice else None, subtitles=any(subs),
                                 language=p.get("language", "en"), progress=progress)
    any_demo = any(c.is_demo for c in clips)
    job.is_demo = any_demo
    job.save(update_fields=["is_demo"])
    return save_asset(job.user, "video", path=out, ext="mp4", title=(p.get("title") or "Edited video") + (" (DEMO)" if any_demo else ""),
                      is_demo=any_demo, data={"warnings": result["warnings"]})


HANDLERS = {
    "photo_video": handle_photo_video, "text_video": handle_text_video, "image": handle_image,
    "tts": handle_tts, "avatar": handle_avatar, "script": handle_script,
    "lic_script": handle_lic_script, "lic_clip": handle_lic_clip, "lic_audio": handle_lic_audio,
    "lic_merge": handle_lic_merge, "editor_export": handle_editor_export,
}
