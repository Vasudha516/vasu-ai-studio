from django.conf import settings
from django.db import models
from django.urls import reverse

from video_generator.models import ASPECT_CHOICES, Asset

from .constants import CATEGORIES, DEFAULT_DISCLAIMER, LENGTHS


class LicProject(models.Model):
    LANGS = [("te", "Telugu"), ("en", "English")]
    GENDERS = [("female", "Female voice"), ("male", "Male voice")]
    TRANSITIONS = [("fade", "Fade"), ("none", "None")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lic_projects")
    title = models.CharField(max_length=140)
    category = models.CharField(max_length=24, choices=CATEGORIES, default="awareness")
    language = models.CharField(max_length=2, choices=LANGS, default="te")
    aspect = models.CharField(max_length=5, choices=ASPECT_CHOICES, default="9:16")
    duration_seconds = models.PositiveIntegerField(choices=LENGTHS, default=60)
    voice_gender = models.CharField(max_length=6, choices=GENDERS, default="male")
    voice_speed = models.FloatField(default=1.0)
    topic = models.TextField(blank=True)
    audience = models.CharField(max_length=160, blank=True)
    tone = models.CharField(max_length=80, blank=True, default="Warm, trustworthy, professional")
    source_material = models.TextField(blank=True, help_text="Approved facts supplied by the agent. The AI may only use these.")

    agent_photo = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    logo = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    music = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    logo_authorized = models.BooleanField(default=False)
    photo_authorized = models.BooleanField(default=False)

    agent_name = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    cta = models.CharField(max_length=200, blank=True)
    intro_text = models.CharField(max_length=140, blank=True)
    disclaimer = models.CharField(max_length=240, default=DEFAULT_DISCLAIMER, blank=True)
    transition = models.CharField(max_length=5, choices=TRANSITIONS, default="fade")
    subtitles = models.BooleanField(default=True)

    script_status = models.CharField(max_length=10, blank=True)  # "", running, done, failed
    script_error = models.CharField(max_length=240, blank=True)
    merge_status = models.CharField(max_length=10, blank=True)
    merge_error = models.CharField(max_length=240, blank=True)
    final_video = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("lic_project", args=[self.pk])


class LicScene(models.Model):
    project = models.ForeignKey(LicProject, on_delete=models.CASCADE, related_name="scenes")
    order = models.PositiveIntegerField(default=0)
    narration = models.TextField(blank=True)
    subtitle = models.CharField(max_length=400, blank=True)
    visual_prompt = models.TextField(blank=True)
    needs_review = models.BooleanField(default=False)
    review_notes = models.TextField(blank=True)
    clip = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    audio = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    clip_status = models.CharField(max_length=10, blank=True)  # "", queued, running, done, failed
    audio_status = models.CharField(max_length=10, blank=True)
    clip_error = models.CharField(max_length=240, blank=True)
    audio_error = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["order", "id"]
