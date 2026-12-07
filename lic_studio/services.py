from django.conf import settings
from django.db import transaction

from .compliance import flag_claims, review_note
from .models import LicScene


def apply_script_to_project(project, script):
    """Replace the project's scenes with a freshly generated script and flag unverified claims."""
    with transaction.atomic():
        project.scenes.all().delete()
        notes_extra = script.get("review_notes") or []
        for i, s in enumerate(script["scenes"][: settings.MAX_LIC_SCENES]):
            flags = flag_claims(s["narration"] + " " + s["subtitle"], project.source_material)
            note = review_note(flags)
            LicScene.objects.create(
                project=project,
                order=i,
                narration=s["narration"],
                subtitle=s["subtitle"],
                visual_prompt=s["video_prompt"] or s["image_prompt"],
                needs_review=bool(flags),
                review_notes=note,
            )
        if notes_extra and project.scenes.exists():
            first = project.scenes.first()
            first.review_notes = (first.review_notes + "\nModel notes: " + " | ".join(notes_extra))[:1500].strip()
            first.needs_review = True
            first.save(update_fields=["review_notes", "needs_review"])
        if script.get("title") and not project.title.strip():
            project.title = script["title"][:140]
        project.script_status = "done"
        project.script_error = ""
        project.save()


def recheck_scene(scene):
    flags = flag_claims(scene.narration + " " + scene.subtitle, scene.project.source_material)
    scene.needs_review = bool(flags)
    scene.review_notes = review_note(flags)
    return scene
