import io
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from video_generator.models import Asset, GenerationJob, TrendingCategory, VideoTemplate

User = get_user_model()
TMP = tempfile.mkdtemp()


def png_bytes(size=(64, 96), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 90, 200)).save(buf, fmt)
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TMP, JOBS_EAGER=True, AI_MODE="demo", ANTHROPIC_API_KEY="", DAILY_JOB_LIMIT=50)
class StudioTests(TestCase):
    def setUp(self):
        cache.clear()
        self.alice = User.objects.create_user("alice", "a@example.com", "Str0ng-pass-123")
        self.bob = User.objects.create_user("bob", "b@example.com", "Str0ng-pass-123")
        self.client.login(username="alice", password="Str0ng-pass-123")

    def upload(self, name="p.png", content=None, consent="true", client=None):
        c = client or self.client
        f = SimpleUploadedFile(name, content or png_bytes(), content_type="image/png")
        return c.post(reverse("api_upload_image"), {"file": f, "consent": consent})

    # ---- uploads
    def test_image_upload_ok_and_private(self):
        r = self.upload()
        self.assertEqual(r.status_code, 200)
        aid = r.json()["id"]
        self.assertEqual(self.client.get(reverse("asset_file", args=[aid])).status_code, 200)

    def test_upload_requires_consent(self):
        self.assertEqual(self.upload(consent="").status_code, 400)

    def test_upload_rejects_wrong_extension_and_fake_image(self):
        self.assertEqual(self.upload(name="x.gif").status_code, 400)
        self.assertEqual(self.upload(name="x.png", content=b"not an image").status_code, 400)

    @override_settings(MAX_IMAGE_UPLOAD_MB=0)
    def test_upload_rejects_too_large(self):
        self.assertEqual(self.upload().status_code, 400)

    # ---- isolation
    def test_other_user_cannot_read_or_delete_file(self):
        aid = self.upload().json()["id"]
        other = self.client_class()
        other.login(username="bob", password="Str0ng-pass-123")
        self.assertEqual(other.get(reverse("asset_file", args=[aid])).status_code, 404)
        self.assertEqual(other.post(reverse("api_asset_delete", args=[aid])).status_code, 404)
        self.assertTrue(Asset.objects.filter(pk=aid).exists())

    def test_anonymous_cannot_use_api_or_files(self):
        aid = self.upload().json()["id"]
        anon = self.client_class()
        self.assertEqual(anon.get(reverse("asset_file", args=[aid])).status_code, 302)
        r = anon.post(reverse("api_job_text_video"), data="{}", content_type="application/json")
        self.assertIn(r.status_code, (401, 403))

    def test_job_status_isolated(self):
        r = self.client.post(reverse("api_job_text_video"), {"prompt": "sunrise"}, content_type="application/json")
        jid = r.json()["job_id"]
        other = self.client_class()
        other.login(username="bob", password="Str0ng-pass-123")
        self.assertEqual(other.get(reverse("api_job_detail", args=[jid])).status_code, 404)

    def test_cannot_use_someone_elses_photo(self):
        aid = self.upload().json()["id"]
        other = self.client_class()
        other.login(username="bob", password="Str0ng-pass-123")
        r = other.post(reverse("api_job_photo_video"), {"asset_ids": [aid]}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    # ---- jobs (real FFmpeg, demo mode)
    def test_demo_photo_to_video_job_succeeds_and_is_marked_demo(self):
        aid = self.upload().json()["id"]
        r = self.client.post(reverse("api_job_photo_video"), {"asset_ids": [aid], "prompt": "slow zoom", "aspect": "9:16"}, content_type="application/json")
        job = self.client.get(reverse("api_job_detail", args=[r.json()["job_id"]])).json()
        self.assertEqual(job["status"], "succeeded", job)
        self.assertTrue(job["is_demo"])
        self.assertTrue(job["result"]["is_demo"])
        self.assertIn("DEMO", job["result"]["title"])
        video = self.client.get(job["result"]["url"])
        self.assertEqual(video.status_code, 200)
        self.assertEqual(self.client.get(job["result"]["url"], HTTP_RANGE="bytes=0-99").status_code, 206)
        dl = self.client.get(job["result"]["download_url"])
        self.assertIn("attachment", dl["Content-Disposition"])

    def test_text_video_empty_prompt_rejected(self):
        r = self.client.post(reverse("api_job_text_video"), {"prompt": "  "}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_real_mode_without_token_fails_honestly(self):
        aid = self.upload().json()["id"]
        with override_settings(AI_MODE="real", REPLICATE_API_TOKEN=""):
            r = self.client.post(reverse("api_job_photo_video"), {"asset_ids": [aid]}, content_type="application/json")
        job = GenerationJob.objects.get(pk=r.json()["job_id"])
        self.assertEqual(job.status, "failed")
        self.assertIn("REPLICATE_API_TOKEN", job.message)
        self.assertIsNone(job.result_asset)

    def test_image_and_voice_demo(self):
        for url, payload in ((reverse("api_job_image"), {"prompt": "a temple"}), (reverse("api_job_tts"), {"text": "నమస్కారం", "language": "te"})):
            r = self.client.post(url, payload, content_type="application/json")
            job = self.client.get(reverse("api_job_detail", args=[r.json()["job_id"]])).json()
            self.assertEqual(job["status"], "succeeded", job)
            self.assertTrue(job["result"]["is_demo"])

    def test_avatar_requires_authorization(self):
        aid = self.upload().json()["id"]
        r = self.client.post(reverse("api_job_avatar"), {"asset_id": aid, "script": "hi"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    @override_settings(DAILY_JOB_LIMIT=1)
    def test_daily_quota(self):
        p = {"prompt": "a"}
        self.assertEqual(self.client.post(reverse("api_job_text_video"), p, content_type="application/json").status_code, 200)
        self.assertEqual(self.client.post(reverse("api_job_text_video"), p, content_type="application/json").status_code, 429)

    # ---- scripts
    def test_script_offline_template_is_labelled(self):
        r = self.client.post(reverse("api_job_script"), {"topic": "Why save early", "language": "en", "duration_seconds": 30}, content_type="application/json")
        job = self.client.get(reverse("api_job_detail", args=[r.json()["job_id"]])).json()
        self.assertEqual(job["status"], "succeeded", job)
        notes = " ".join(job["result"]["data"]["review_notes"])
        self.assertIn("OFFLINE TEMPLATE", notes)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_script_with_mocked_anthropic(self):
        fake = mock.Mock(status_code=200)
        fake.json.return_value = {"content": [{"type": "text", "text": '{"title":"T","scenes":[{"narration":"Hello","subtitle":"Hello","image_prompt":"a","video_prompt":"b"}],"review_notes":[]}'}]}
        with mock.patch("ai_services.llm.requests.post", return_value=fake) as post:
            r = self.client.post(reverse("api_job_script"), {"topic": "x"}, content_type="application/json")
        job = self.client.get(reverse("api_job_detail", args=[r.json()["job_id"]])).json()
        self.assertEqual(job["status"], "succeeded", job)
        self.assertEqual(job["result"]["data"]["title"], "T")
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "test-key")

    @override_settings(ANTHROPIC_API_KEY="bad")
    def test_script_provider_auth_error_is_friendly(self):
        fake = mock.Mock(status_code=401, text="x")
        with mock.patch("ai_services.llm.requests.post", return_value=fake):
            r = self.client.post(reverse("api_job_script"), {"topic": "x"}, content_type="application/json")
        job = GenerationJob.objects.get(pk=r.json()["job_id"])
        self.assertEqual(job.status, "failed")
        self.assertNotIn("Traceback", job.message)

    # ---- pages / templates
    def test_all_pages_render(self):
        for name in ("home", "photo_to_video", "text_to_video", "trending", "image_generator", "avatar", "script_writer",
                     "voice_studio", "editor", "creations", "templates_page", "settings_page", "lic_list", "profile"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 200, name)

    def test_template_selection_prefills_prompt(self):
        cat = TrendingCategory.objects.create(name="Cinematic", slug="cinematic")
        t = VideoTemplate.objects.create(category=cat, title="Golden", prompt="UNIQUE-PROMPT-TEXT")
        r = self.client.get(reverse("photo_to_video") + f"?template={t.pk}")
        self.assertContains(r, "UNIQUE-PROMPT-TEXT")
        self.assertContains(self.client.get(reverse("trending")), "not live trend data")

    def test_demo_banner_visible(self):
        self.assertContains(self.client.get(reverse("home")), "DEMO MODE")

    def test_manage_requires_staff(self):
        self.assertEqual(self.client.get(reverse("manage_overview")).status_code, 302)

    def test_api_keys_never_in_pages(self):
        with override_settings(ANTHROPIC_API_KEY="sk-secret-123", REPLICATE_API_TOKEN="r8_secret"):
            for name in ("home", "settings_page", "photo_to_video"):
                body = self.client.get(reverse(name)).content.decode()
                self.assertNotIn("sk-secret-123", body)
                self.assertNotIn("r8_secret", body)
