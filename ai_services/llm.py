"""Text AI: script writing and photo analysis via the Anthropic Messages API.

Works in both demo and real mode (script writing is cheap). If no ANTHROPIC_API_KEY is set,
a plainly-labelled offline template is returned so the app still works; it is NOT AI output.
"""
import base64
import logging

import requests
from django.conf import settings

from . import prompts
from .base import ProviderError

log = logging.getLogger(__name__)
API_URL = "https://api.anthropic.com/v1/messages"


def llm_configured():
    return bool(settings.ANTHROPIC_API_KEY)


def _call(system, content, max_tokens, timeout=150):
    if not llm_configured():
        raise ProviderError("The AI writing service is not configured.")
    try:
        resp = requests.post(
            API_URL,
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": content}],
            },
            timeout=timeout,
        )
    except requests.RequestException as exc:
        log.warning("Anthropic request failed: %s", exc)
        raise ProviderError("Could not reach the AI writing service. Please try again.")
    if resp.status_code in (401, 403):
        raise ProviderError("The AI writing service rejected the API key. The site owner must check ANTHROPIC_API_KEY.")
    if resp.status_code == 429:
        raise ProviderError("The AI writing service is rate-limited right now. Please try again in a minute.")
    if resp.status_code >= 400:
        log.warning("Anthropic error %s: %s", resp.status_code, resp.text[:300])
        raise ProviderError("The AI writing service returned an error. Please try again.")
    blocks = resp.json().get("content", [])
    return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")


def generate_script(params):
    """Returns {"title","scenes":[...],"review_notes":[...],"provider": str}."""
    system, user, count = prompts.build_script_request(params, max_scenes=settings.MAX_LIC_SCENES)
    if not llm_configured():
        return offline_script(params, count)
    max_tokens = min(16000, 1200 + count * 450)
    last_error = None
    for _ in range(2):  # one retry if the model returns malformed JSON
        text = _call(system, user, max_tokens)
        try:
            data = prompts.clean_script(prompts.extract_json(text), settings.MAX_LIC_SCENES)
            data["provider"] = f"anthropic:{settings.ANTHROPIC_MODEL}"
            return data
        except (ValueError, KeyError) as exc:
            last_error = exc
    raise ProviderError(f"The AI returned a script in an unexpected format ({last_error}). Please try again.")


def offline_script(params, count):
    """Template used when no LLM key is configured. Clearly labelled; contains no invented claims."""
    topic = params.get("topic") or "your topic"
    lang_te = params.get("language") == "te"
    source = (params.get("source_material") or "").strip()
    sentences = [s.strip() for s in source.replace("\n", " ").split(".") if s.strip()]
    scenes = []
    for i in range(count):
        if i == 0:
            text = f"{topic}" if not lang_te else f"{topic}"
        elif i == count - 1:
            text = params.get("cta") or ("Contact me today." if not lang_te else "ఈరోజే నన్ను సంప్రదించండి.")
        elif sentences:
            text = sentences[(i - 1) % len(sentences)]
        else:
            text = f"Key point {i} about {topic}. (Edit this text.)" if not lang_te else f"{topic} గురించి ముఖ్యాంశం {i}. (ఈ వచనాన్ని సవరించండి.)"
        scenes.append(
            {
                "narration": text,
                "subtitle": text,
                "dialogue": "",
                "image_prompt": f"Professional cinematic photo related to {topic}, soft lighting",
                "video_prompt": f"Slow camera push-in, professional warm lighting, scene {i + 1} about {topic}",
            }
        )
    return {
        "title": str(topic)[:140],
        "scenes": scenes,
        "review_notes": [
            "OFFLINE TEMPLATE: no ANTHROPIC_API_KEY is configured, so this is a simple placeholder, not AI-written. "
            "Edit every scene before use."
        ],
        "provider": "offline-template",
    }


def analyze_image(image_path, style_names):
    """Vision analysis -> {"description","suggestions":[{style,reason,prompt}],"provider"}."""
    if not llm_configured():
        return generic_suggestions(style_names)
    with open(image_path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode()
    media_type = "image/png" if str(image_path).lower().endswith(".png") else "image/jpeg"
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": b64}},
        {"type": "text", "text": "Available style names: " + ", ".join(style_names)},
    ]
    text = _call(prompts.VISION_SYSTEM, content, 900, timeout=90)
    try:
        data = prompts.extract_json(text)
        suggestions = [
            {"style": str(s.get("style", ""))[:60], "reason": str(s.get("reason", ""))[:200], "prompt": str(s.get("prompt", ""))[:500]}
            for s in data.get("suggestions", [])[:4]
        ]
        if not suggestions:
            raise ValueError("none")
        return {"description": str(data.get("description", ""))[:300], "suggestions": suggestions, "provider": "anthropic-vision"}
    except (ValueError, KeyError):
        raise ProviderError("The photo analysis came back in an unexpected format. Please try again.")


def generic_suggestions(style_names):
    picks = (style_names or ["Cinematic"])[:3]
    return {
        "description": "AI photo analysis is not configured (no ANTHROPIC_API_KEY), so these are generic suggestions.",
        "suggestions": [
            {
                "style": s,
                "reason": "Popular style (not based on analysis of your photo).",
                "prompt": f"{s} style, gentle camera movement, soft lighting, keep the person's face and appearance unchanged",
            }
            for s in picks
        ],
        "provider": "generic",
    }
