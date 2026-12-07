"""Image-to-video, text-to-video and talking-avatar through Replicate (paid, bring your own model)."""
import base64
import os

from .. import replicate_client as rc
from ..base import ProviderNotConfigured


def _data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = {"png": "image/png", ".png": "image/png", ".wav": "audio/wav", ".mp3": "audio/mpeg"}.get(ext, "image/jpeg")
    with open(path, "rb") as fh:
        return f"data:{mime};base64,{base64.b64encode(fh.read()).decode()}"


def _model(var, label):
    model = os.environ.get(var, "").strip()
    if not model:
        raise ProviderNotConfigured(f"{var} is not set. Choose a {label} model on replicate.com and put its name in {var}.")
    return model


def _inputs(prefix, prompt=None, aspect=None, seconds=None):
    data = rc.env_json(f"{prefix}_EXTRA")
    if prompt is not None:
        data[os.environ.get(f"{prefix}_PROMPT_FIELD", "prompt")] = prompt
    aspect_field = os.environ.get("REPLICATE_ASPECT_FIELD", "")
    if aspect and aspect_field:
        data[aspect_field] = aspect
    seconds_field = os.environ.get("REPLICATE_DURATION_FIELD", "")
    if seconds and seconds_field:
        data[seconds_field] = seconds
    return data


class ReplicateVideoProvider:
    name = "replicate"

    def image_to_video(self, image_path, prompt, aspect="9:16", seconds=5, on_poll=None):
        model = _model("REPLICATE_I2V_MODEL", "image-to-video")
        data = _inputs("REPLICATE_I2V", prompt, aspect, seconds)
        data[os.environ.get("REPLICATE_I2V_IMAGE_FIELD", "image")] = _data_uri(image_path)
        return rc.download(rc.run(model, data, on_poll=on_poll))

    def text_to_video(self, prompt, aspect="9:16", seconds=5, on_poll=None):
        model = _model("REPLICATE_T2V_MODEL", "text-to-video")
        data = _inputs("REPLICATE_T2V", prompt, aspect, seconds)
        return rc.download(rc.run(model, data, on_poll=on_poll))

    def talking_avatar(self, image_path, audio_path, on_poll=None):
        model = _model("REPLICATE_AVATAR_MODEL", "talking-avatar")
        data = _inputs("REPLICATE_AVATAR")
        data[os.environ.get("REPLICATE_AVATAR_IMAGE_FIELD", "image")] = _data_uri(image_path)
        data[os.environ.get("REPLICATE_AVATAR_AUDIO_FIELD", "audio")] = _data_uri(audio_path)
        return rc.download(rc.run(model, data, on_poll=on_poll))
