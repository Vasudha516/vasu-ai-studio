"""Text-to-speech providers (Telugu + English, male/female).

* azure  - Azure AI Speech (official API; commercial use allowed under Microsoft's terms; has a free
           monthly allowance - check Microsoft's current pricing page for limits).
* edge   - `edge-tts` package. Free, no key, good Telugu voices, BUT it uses an unofficial endpoint:
           fine for learning/testing, NOT recommended for commercial products.
* demo   - a quiet beep, clearly not speech.
"""
import asyncio
import os
import tempfile
from xml.sax.saxutils import escape

import requests
from django.conf import settings

from .. import media_tools
from ..base import ProviderError, ProviderNotConfigured

VOICES = {
    ("te", "female"): "te-IN-ShrutiNeural",
    ("te", "male"): "te-IN-MohanNeural",
    ("en", "female"): "en-IN-NeerjaNeural",
    ("en", "male"): "en-IN-PrabhatNeural",
}


def _voice(language, gender):
    return VOICES.get((language, gender), VOICES[("en", "female")])


def _rate(speed):
    pct = int(round((float(speed) - 1.0) * 100))
    return f"{pct:+d}%"


class DemoTTS:
    name = "demo"
    is_demo = True
    ext = "wav"

    def synthesize(self, text, language="en", gender="female", speed=1.0):
        seconds = max(1.5, min(20.0, len(text.split()) / 2.5))
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo.wav")
            media_tools.make_demo_tone(out, round(seconds, 1))
            with open(out, "rb") as fh:
                return fh.read()


class AzureTTS:
    name = "azure"
    is_demo = False
    ext = "mp3"

    def synthesize(self, text, language="en", gender="female", speed=1.0):
        if not settings.AZURE_SPEECH_KEY:
            raise ProviderNotConfigured("AZURE_SPEECH_KEY is not set.")
        voice = _voice(language, gender)
        lang = "te-IN" if language == "te" else "en-IN"
        ssml = (
            f"<speak version='1.0' xml:lang='{lang}'><voice name='{voice}'>"
            f"<prosody rate='{_rate(speed)}'>{escape(text)}</prosody></voice></speak>"
        )
        url = f"https://{settings.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
        try:
            resp = requests.post(
                url,
                headers={
                    "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
                    "Content-Type": "application/ssml+xml",
                    "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
                    "User-Agent": "vasu-ai-studio",
                },
                data=ssml.encode("utf-8"),
                timeout=120,
            )
        except requests.RequestException:
            raise ProviderError("The voice service could not be reached. Please try again.")
        if resp.status_code in (401, 403):
            raise ProviderError("The voice service rejected the key (or the free quota is used up).")
        if resp.status_code == 429:
            raise ProviderError("The voice service is rate-limited. Please wait a minute.")
        if resp.status_code != 200:
            raise ProviderError("The voice service returned an error. Please try again.")
        return resp.content


class EdgeTTS:
    name = "edge"
    is_demo = False
    ext = "mp3"

    def synthesize(self, text, language="en", gender="female", speed=1.0):
        try:
            import edge_tts
        except ImportError:
            raise ProviderNotConfigured("The 'edge-tts' package is not installed.")

        async def _go(path):
            await edge_tts.Communicate(text, _voice(language, gender), rate=_rate(speed)).save(path)

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "voice.mp3")
            try:
                asyncio.run(_go(out))
            except Exception:
                raise ProviderError("The free voice service failed or is unavailable. Please try again later.")
            with open(out, "rb") as fh:
                data = fh.read()
        if not data:
            raise ProviderError("The free voice service returned no audio.")
        return data


def get_provider():
    if settings.AI_MODE != "real":
        return DemoTTS()
    choice = settings.TTS_PROVIDER
    if choice == "azure" or (not choice and settings.AZURE_SPEECH_KEY):
        return AzureTTS()
    if choice in ("edge", ""):
        try:
            import edge_tts  # noqa: F401

            return EdgeTTS()
        except ImportError:
            pass
    raise ProviderNotConfigured("No voice provider is configured. Set AZURE_SPEECH_KEY (recommended) or install edge-tts.")
