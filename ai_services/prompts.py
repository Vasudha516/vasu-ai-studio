"""Prompt builders and JSON helpers (pure Python)."""
import json
import re

SCRIPT_SYSTEM = """You are a professional video scriptwriter for short and long marketing/educational videos.
Return ONLY valid JSON, no markdown fences, no commentary.
Schema:
{"title": str,
 "scenes": [{"narration": str, "subtitle": str, "dialogue": str, "image_prompt": str, "video_prompt": str}],
 "review_notes": [str]}
Rules:
- narration and subtitle are written in the requested language (Telugu must use proper Telugu Unicode script).
- image_prompt and video_prompt are ALWAYS in English, describe visuals only (camera, setting, lighting, motion). Never ask for text or logos inside the picture.
- Keep each narration to the requested word count so it fits the scene length.
- Do not invent facts, statistics, prices, returns, guarantees or names of products."""

LIC_RULES = """
This is for an independent insurance agent promoting life insurance. Extra rules:
- Use ONLY facts found in SOURCE MATERIAL. If a statement needs a number, plan name, benefit, return, premium, tax claim or guarantee that is not in SOURCE MATERIAL, DO NOT write it. Write general awareness wording instead.
- Never write that anything is guaranteed or assured, and never quote returns or premiums unless they appear in SOURCE MATERIAL.
- Never claim the video is official or made by LIC/the corporation. The speaker is an agent.
- If a sentence still needs checking by a human, add a short note about it to review_notes.
- Tone: respectful, clear and trustworthy. Suitable for families."""

VISION_SYSTEM = """You help choose a video style for a user's photo. Look only at visible, non-sensitive content:
lighting, framing, background, colours, mood, number of people. NEVER guess identity, age, ethnicity, religion,
health, relationships, or anything personal. Return ONLY JSON:
{"description": str, "suggestions": [{"style": str, "reason": str, "prompt": str}]}
Give 3 suggestions. "style" must be one of the provided style names. "prompt" is an English animation prompt
(camera motion, mood, lighting) that keeps the person's face and appearance unchanged."""


def words_per_scene(language, seconds):
    rate = 2.2 if language == "en" else 1.7  # approximate spoken words per second
    return max(8, int(seconds * rate))


def scene_plan(duration_seconds):
    """Return (number_of_scenes, seconds_per_scene)."""
    per = 5 if duration_seconds <= 90 else 8
    count = max(3, round(duration_seconds / per))
    return count, per


def build_script_request(p, max_scenes=40):
    lang_name = "Telugu" if p.get("language") == "te" else "English"
    duration = int(p.get("duration_seconds") or 30)
    count, per = scene_plan(duration)
    count = min(count, max_scenes)
    lines = [
        f"Topic: {p.get('topic', '')}",
        f"Category: {p.get('category', 'general')}",
        f"Language for narration and subtitles: {lang_name}",
        f"Total length: about {duration} seconds, exactly {count} scenes of about {per} seconds each.",
        f"Each narration should be about {words_per_scene(p.get('language', 'en'), per)} words.",
        f"Target audience: {p.get('audience') or 'general public'}",
        f"Tone: {p.get('tone') or 'professional and friendly'}",
        f"Call to action for the last scene: {p.get('cta') or 'none'}",
    ]
    if p.get("source_material"):
        lines.append("SOURCE MATERIAL (approved by the user; the only facts you may use):\n" + p["source_material"][:6000])
    elif p.get("lic_mode"):
        lines.append("SOURCE MATERIAL: none supplied. Write general awareness content with no figures or product names.")
    system = SCRIPT_SYSTEM + (LIC_RULES if p.get("lic_mode") else "")
    return system, "\n".join(lines), count


def extract_json(text):
    """Parse a JSON object out of a model reply (tolerates code fences and surrounding text)."""
    if not text:
        raise ValueError("empty reply")
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    return json.loads(cleaned[start : end + 1])


def clean_script(data, max_scenes=40):
    """Validate/normalise the model's script JSON into a predictable shape."""
    scenes = []
    for raw in (data.get("scenes") or [])[:max_scenes]:
        if not isinstance(raw, dict):
            continue
        scenes.append(
            {
                "narration": str(raw.get("narration", "")).strip()[:1200],
                "subtitle": str(raw.get("subtitle") or raw.get("narration", "")).strip()[:400],
                "dialogue": str(raw.get("dialogue", "")).strip()[:600],
                "image_prompt": str(raw.get("image_prompt", "")).strip()[:600],
                "video_prompt": str(raw.get("video_prompt", "")).strip()[:600],
            }
        )
    if not scenes:
        raise ValueError("no scenes in script")
    notes = [str(n)[:300] for n in (data.get("review_notes") or []) if n][:20]
    return {"title": str(data.get("title", "Untitled video"))[:140], "scenes": scenes, "review_notes": notes}


def script_to_text(script):
    out = [script.get("title", "Script"), ""]
    for i, s in enumerate(script["scenes"], 1):
        out += [f"SCENE {i}", f"Narration: {s['narration']}", f"Subtitle: {s['subtitle']}"]
        if s.get("dialogue"):
            out.append(f"Dialogue: {s['dialogue']}")
        out += [f"Image prompt: {s['image_prompt']}", f"Video prompt: {s['video_prompt']}", ""]
    if script.get("review_notes"):
        out.append("NEEDS HUMAN REVIEW:")
        out += [f"- {n}" for n in script["review_notes"]]
    return "\n".join(out)
