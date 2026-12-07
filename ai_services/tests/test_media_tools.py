import os
import tempfile

from django.test import SimpleTestCase
from PIL import Image

from ai_services import media_tools as m, prompts


class MediaToolsTests(SimpleTestCase):
    def test_compose_all_aspects(self):
        with tempfile.TemporaryDirectory() as wd:
            Image.new("RGB", (300, 400), (10, 120, 200)).save(f"{wd}/p.png")
            clip = m.image_to_clip(f"{wd}/p.png", f"{wd}/c.mp4", m.ASPECTS["9:16"], seconds=1)
            tone = m.make_demo_tone(f"{wd}/t.wav", 1.5)
            for aspect in m.ASPECTS:
                out = f"{wd}/o.mp4"
                res = m.compose([{"clip": clip, "audio": tone, "subtitle": "hello"}], out, f"{wd}/w{aspect[0]}", aspect=aspect,
                                intro={"title": "Intro"}, outro={"title": "Bye"})
                self.assertTrue(os.path.getsize(out) > 1000)
                self.assertGreater(res["duration"], 5)

    def test_empty_compose_errors(self):
        with tempfile.TemporaryDirectory() as wd:
            with self.assertRaises(m.MediaError):
                m.compose([], f"{wd}/o.mp4", wd)

    def test_srt_format(self):
        self.assertEqual(m.srt_time(3661.5), "01:01:01,500")


class PromptTests(SimpleTestCase):
    def test_extract_json_handles_fences(self):
        self.assertEqual(prompts.extract_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_clean_script_requires_scenes(self):
        with self.assertRaises(ValueError):
            prompts.clean_script({"scenes": []})

    def test_lic_prompt_forbids_inventing(self):
        system, user, n = prompts.build_script_request({"topic": "t", "language": "te", "duration_seconds": 360, "lic_mode": True})
        self.assertIn("ONLY facts found in SOURCE MATERIAL", system)
        self.assertGreater(n, 20)
