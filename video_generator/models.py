import os
import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse

ASPECT_CHOICES = [("9:16", "9:16 Vertical"), ("16:9", "16:9 Landscape"), ("1:1", "1:1 Square")]


class TrendingCategory(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=8, default="✨", help_text="One emoji")
    description = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "trending categories"

    def __str__(self):
        return self.name


class VideoTemplate(models.Model):
    """An admin-curated style. These are NOT live trend data; admins update them by hand."""

    category = models.ForeignKey(TrendingCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="templates")
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=240, blank=True)
    prompt = models.TextField(help_text="Animation prompt. Describe camera, mood and lighting. Do not name real people.")
    default_aspect = models.CharField(max_length=5, choices=ASPECT_CHOICES, default="9:16")
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category__order", "title"]

    def __str__(self):
        return self.title


class ProviderSetting(models.Model):
    """Admin switchboard and notes for providers. API keys are NEVER stored here (environment only)."""

    KINDS = [("llm", "Script/vision"), ("image", "Image"), ("video", "Video"), ("tts", "Voice"), ("avatar", "Avatar")]
    kind = models.CharField(max_length=10, choices=KINDS)
    provider = models.CharField(max_length=60)
    enabled = models.BooleanField(default=True)
    requires_payment = models.BooleanField(default=False)
    notes = models.TextField(blank=True, help_text="Usage limits, pricing notes, licence notes")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("kind", "provider")

    def __str__(self):
        return f"{self.get_kind_display()}: {self.provider}"


class Announcement(models.Model):
    title = models.CharField(max_length=120)
    message = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


def asset_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"users/{instance.user_id}/{instance.kind}/{uuid.uuid4().hex}{ext}"


class Asset(models.Model):
    KINDS = [
        ("image", "Image"), ("logo", "Logo"), ("video", "Video"),
        ("audio", "Audio"), ("music", "Music"), ("script", "Script"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assets")
    kind = models.CharField(max_length=10, choices=KINDS, db_index=True)
    title = models.CharField(max_length=160, blank=True)
    file = models.FileField(upload_to=asset_upload_to, blank=True, null=True)
    text = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    is_demo = models.BooleanField(default=False)
    consent_confirmed = models.BooleanField(default=False)
    size = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} #{self.pk} ({self.user})"

    @property
    def url(self):
        return reverse("asset_file", args=[self.pk]) if self.file else ""

    @property
    def download_url(self):
        return self.url + "?download=1" if self.file else reverse("asset_text", args=[self.pk])


class GenerationJob(models.Model):
    KINDS = [
        ("photo_video", "Photo to video"), ("text_video", "Text to video"), ("image", "Image"),
        ("tts", "Voice"), ("avatar", "Talking avatar"), ("script", "Script"),
        ("lic_script", "LIC script"), ("lic_clip", "LIC scene clip"), ("lic_audio", "LIC scene voice"),
        ("lic_merge", "LIC merge"), ("editor_export", "Editor export"),
    ]
    QUEUED, RUNNING, SUCCEEDED, FAILED = "queued", "running", "succeeded", "failed"
    STATUSES = [(QUEUED, "Queued"), (RUNNING, "Running"), (SUCCEEDED, "Succeeded"), (FAILED, "Failed")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="jobs")
    kind = models.CharField(max_length=20, choices=KINDS, db_index=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=QUEUED, db_index=True)
    progress = models.PositiveSmallIntegerField(default=0)
    message = models.CharField(max_length=240, blank=True)
    params = models.JSONField(default=dict, blank=True)
    provider = models.CharField(max_length=40, blank=True)
    is_demo = models.BooleanField(default=False)
    result_asset = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    error = models.TextField(blank=True, help_text="Technical detail (admin only)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk} [{self.status}]"
