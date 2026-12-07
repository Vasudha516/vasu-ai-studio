from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

ASPECTS = [("9:16", "9:16 Vertical"), ("16:9", "16:9 Landscape"), ("1:1", "1:1 Square")]
CATEGORIES = [
    ("policy_ad", "LIC policy advertisement"), ("awareness", "Insurance awareness video"),
    ("agent_intro", "Agent introduction video"), ("family_protection", "Family protection awareness"),
    ("education", "Life insurance education"), ("customer_awareness", "Customer awareness video"),
    ("retirement", "Retirement planning education"), ("child_future", "Child future planning education"),
    ("promo", "Promotional video"), ("corporate", "Professional corporate video"),
]
LENGTHS = [(30, "Short promo (~30 sec)"), (60, "Short (~1 min)"), (180, "Medium (~3 min)"), (360, "Long-form (~6 min)")]


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("video_generator", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="LicProject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=140)),
                ("category", models.CharField(choices=CATEGORIES, default="awareness", max_length=24)),
                ("language", models.CharField(choices=[("te", "Telugu"), ("en", "English")], default="te", max_length=2)),
                ("aspect", models.CharField(choices=ASPECTS, default="9:16", max_length=5)),
                ("duration_seconds", models.PositiveIntegerField(choices=LENGTHS, default=60)),
                ("voice_gender", models.CharField(choices=[("female", "Female voice"), ("male", "Male voice")], default="male", max_length=6)),
                ("voice_speed", models.FloatField(default=1.0)),
                ("topic", models.TextField(blank=True)),
                ("audience", models.CharField(blank=True, max_length=160)),
                ("tone", models.CharField(blank=True, default="Warm, trustworthy, professional", max_length=80)),
                ("source_material", models.TextField(blank=True, help_text="Approved facts supplied by the agent. The AI may only use these.")),
                ("logo_authorized", models.BooleanField(default=False)),
                ("photo_authorized", models.BooleanField(default=False)),
                ("agent_name", models.CharField(blank=True, max_length=100)),
                ("phone", models.CharField(blank=True, max_length=40)),
                ("cta", models.CharField(blank=True, max_length=200)),
                ("intro_text", models.CharField(blank=True, max_length=140)),
                ("disclaimer", models.CharField(blank=True, default="Independent agent video. Not an official LIC publication. Insurance is subject to policy terms.", max_length=240)),
                ("transition", models.CharField(choices=[("fade", "Fade"), ("none", "None")], default="fade", max_length=5)),
                ("subtitles", models.BooleanField(default=True)),
                ("script_status", models.CharField(blank=True, max_length=10)),
                ("script_error", models.CharField(blank=True, max_length=240)),
                ("merge_status", models.CharField(blank=True, max_length=10)),
                ("merge_error", models.CharField(blank=True, max_length=240)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("agent_photo", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("final_video", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("logo", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("music", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lic_projects", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-updated_at"]},
        ),
        migrations.CreateModel(
            name="LicScene",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order", models.PositiveIntegerField(default=0)),
                ("narration", models.TextField(blank=True)),
                ("subtitle", models.CharField(blank=True, max_length=400)),
                ("visual_prompt", models.TextField(blank=True)),
                ("needs_review", models.BooleanField(default=False)),
                ("review_notes", models.TextField(blank=True)),
                ("clip_status", models.CharField(blank=True, max_length=10)),
                ("audio_status", models.CharField(blank=True, max_length=10)),
                ("clip_error", models.CharField(blank=True, max_length=240)),
                ("audio_error", models.CharField(blank=True, max_length=240)),
                ("audio", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("clip", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="video_generator.asset")),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="scenes", to="lic_studio.licproject")),
            ],
            options={"ordering": ["order", "id"]},
        ),
    ]
