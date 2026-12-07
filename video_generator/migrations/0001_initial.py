from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import video_generator.models


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Announcement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120)),
                ("message", models.TextField()),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="ProviderSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("llm", "Script/vision"), ("image", "Image"), ("video", "Video"), ("tts", "Voice"), ("avatar", "Avatar")], max_length=10)),
                ("provider", models.CharField(max_length=60)),
                ("enabled", models.BooleanField(default=True)),
                ("requires_payment", models.BooleanField(default=False)),
                ("notes", models.TextField(blank=True, help_text="Usage limits, pricing notes, licence notes")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"unique_together": {("kind", "provider")}},
        ),
        migrations.CreateModel(
            name="TrendingCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80)),
                ("slug", models.SlugField(unique=True)),
                ("icon", models.CharField(default="✨", help_text="One emoji", max_length=8)),
                ("description", models.CharField(blank=True, max_length=200)),
                ("order", models.PositiveIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"verbose_name_plural": "trending categories", "ordering": ["order", "name"]},
        ),
        migrations.CreateModel(
            name="VideoTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120)),
                ("description", models.CharField(blank=True, max_length=240)),
                ("prompt", models.TextField(help_text="Animation prompt. Describe camera, mood and lighting. Do not name real people.")),
                ("default_aspect", models.CharField(choices=[("9:16", "9:16 Vertical"), ("16:9", "16:9 Landscape"), ("1:1", "1:1 Square")], default="9:16", max_length=5)),
                ("is_featured", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="templates", to="video_generator.trendingcategory")),
            ],
            options={"ordering": ["category__order", "title"]},
        ),
        migrations.CreateModel(
            name="Asset",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("image", "Image"), ("logo", "Logo"), ("video", "Video"), ("audio", "Audio"), ("music", "Music"), ("script", "Script")], db_index=True, max_length=10)),
                ("title", models.CharField(blank=True, max_length=160)),
                ("file", models.FileField(blank=True, null=True, upload_to=video_generator.models.asset_upload_to)),
                ("text", models.TextField(blank=True)),
                ("data", models.JSONField(blank=True, default=dict)),
                ("is_demo", models.BooleanField(default=False)),
                ("consent_confirmed", models.BooleanField(default=False)),
                ("size", models.BigIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assets", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="GenerationJob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("photo_video", "Photo to video"), ("text_video", "Text to video"), ("image", "Image"), ("tts", "Voice"), ("avatar", "Talking avatar"), ("script", "Script"), ("lic_script", "LIC script"), ("lic_clip", "LIC scene clip"), ("lic_audio", "LIC scene voice"), ("lic_merge", "LIC merge"), ("editor_export", "Editor export")], db_index=True, max_length=20)),
                ("status", models.CharField(choices=[("queued", "Queued"), ("running", "Running"), ("succeeded", "Succeeded"), ("failed", "Failed")], db_index=True, default="queued", max_length=10)),
                ("progress", models.PositiveSmallIntegerField(default=0)),
                ("message", models.CharField(blank=True, max_length=240)),
                ("params", models.JSONField(blank=True, default=dict)),
                ("provider", models.CharField(blank=True, max_length=40)),
                ("is_demo", models.BooleanField(default=False)),
                ("error", models.TextField(blank=True, help_text="Technical detail (admin only)")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("result_asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="jobs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
