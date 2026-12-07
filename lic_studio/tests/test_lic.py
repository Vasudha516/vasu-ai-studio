import io
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from lic_studio.compliance import flag_claims
from lic_studio.models import LicProject

User = get_user_model()
TMP = tempfile.mkdtemp()


class ComplianceTests(SimpleTestCase):
    def test_flags_unsupported_claims(self):
        reasons = {f["reason"] for f in flag_claims("Get 12% guaranteed returns with Jeevan Anand", "")}
        self.assertTrue({"contains a percentage", "uses guarantee/assurance wording"} <= reasons)

    def test_supported_claims_pass(self):
        self.assertEqual(flag_claims("Premium is paid yearly", "Premium is paid yearly."), [])

    def test_plain_awareness_text_passes(self):
        self.assertEqual(flag_claims("Protect your family's future", ""), [])


def png():
    b = io.BytesIO()
    Image.new("RGB", (80, 120), (200, 80, 80)).save(b, "PNG")
    return b.getvalue()


@override_settings(MEDIA_ROOT=TMP, JOBS_EAGER=True, AI_MODE="demo", ANTHROPIC_API_KEY="", DAILY_JOB_LIMIT=200)
class LicFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("papa", "p@example.com", "Str0ng-pass-123")
        User.objects.create_user("eve", "e@example.com", "Str0ng-pass-123")
        self.c = self.client
        self.c.login(username="papa", password="Str0ng-pass-123")
        r = self.c.post(reverse("lic_list"), {"title": "Awareness", "category": "awareness", "language": "en", "aspect": "9:16", "duration_seconds": "30"})
        self.project = LicProject.objects.get()
        self.pid = self.project.pk
        self.assertEqual(r.status_code, 302)

    def api(self, name, *args, data=None):
        return self.c.post(reverse(name, args=[self.pid, *args]), data or {}, content_type="application/json")

    def test_full_workflow_in_demo_mode(self):
        # photo without consent is refused
        f = SimpleUploadedFile("a.png", png(), content_type="image/png")
        self.assertEqual(self.c.post(reverse("lic_api_upload", args=[self.pid]), {"which": "photo", "file": f}).status_code, 400)
        f = SimpleUploadedFile("a.png", png(), content_type="image/png")
        self.assertEqual(self.c.post(reverse("lic_api_upload", args=[self.pid]), {"which": "photo", "file": f, "consent": "true"}).status_code, 200)
        self.api("lic_api_save", data={"topic": "Why family protection matters", "source_material": "Insurance helps families.", "cta": "Call me", "agent_name": "Vasu", "phone": "9999999999"})
        self.assertEqual(self.api("lic_api_script").status_code, 200)
        state = self.c.get(reverse("lic_api_state", args=[self.pid])).json()
        self.assertEqual(state["script_status"], "done", state)
        self.assertGreaterEqual(len(state["scenes"]), 3)
        self.assertEqual(self.api("lic_api_generate_all").status_code, 200)
        state = self.c.get(reverse("lic_api_state", args=[self.pid])).json()
        self.assertTrue(all(s["clip_status"] == "done" and s["audio_status"] == "done" for s in state["scenes"]), state["scenes"])
        self.assertTrue(all(s["clip_demo"] for s in state["scenes"]))
        self.assertEqual(self.api("lic_api_merge").status_code, 200)
        state = self.c.get(reverse("lic_api_state", args=[self.pid])).json()
        self.assertEqual(state["merge_status"], "done", state)
        self.assertTrue(state["final"]["is_demo"])
        self.assertEqual(self.c.get(state["final"]["url"]).status_code, 200)

    def test_merge_refuses_when_clips_missing(self):
        self.api("lic_api_save", data={"topic": "x"})
        self.api("lic_api_script")
        self.api("lic_api_merge")
        state = self.c.get(reverse("lic_api_state", args=[self.pid])).json()
        self.assertEqual(state["merge_status"], "failed")
        self.assertIn("need", state["merge_error"])

    def test_clip_requires_photo_authorization(self):
        self.api("lic_api_save", data={"topic": "x"})
        self.api("lic_api_script")
        scene = self.project.scenes.first()
        self.api("lic_api_scene_clip", scene.pk)
        scene.refresh_from_db()
        self.assertEqual(scene.clip_status, "failed")

    def test_unverified_claims_flagged_in_scenes(self):
        self.api("lic_api_save", data={"topic": "x"})
        self.api("lic_api_script")
        scenes = [{"narration": "Get 12% guaranteed returns", "subtitle": "12% guaranteed", "visual_prompt": "x"}]
        data = self.api("lic_api_scenes", data={"scenes": scenes}).json()
        self.assertTrue(data["scenes"][0]["needs_review"])

    def test_other_user_gets_404(self):
        other = self.client_class()
        other.login(username="eve", password="Str0ng-pass-123")
        self.assertEqual(other.get(reverse("lic_project", args=[self.pid])).status_code, 404)
        self.assertEqual(other.get(reverse("lic_api_state", args=[self.pid])).status_code, 404)
        self.assertEqual(other.post(reverse("lic_api_script", args=[self.pid]), content_type="application/json").status_code, 404)
        self.assertEqual(other.post(reverse("lic_delete", args=[self.pid])).status_code, 404)

    def test_project_pages_render(self):
        self.assertEqual(self.c.get(reverse("lic_list")).status_code, 200)
        r = self.c.get(reverse("lic_project", args=[self.pid]))
        self.assertContains(r, "not affiliated with LIC")
