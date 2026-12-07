"""Minimal Replicate API client (https://replicate.com). PAID: usage is billed per run.

The input field names differ per model, so they are configured through environment
variables rather than hard-coded. Always check the model's page on Replicate.
"""
import json
import logging
import time

import requests
from django.conf import settings

from .base import ProviderError, ProviderNotConfigured

log = logging.getLogger(__name__)
BASE = "https://api.replicate.com/v1"


def _headers():
    if not settings.REPLICATE_API_TOKEN:
        raise ProviderNotConfigured("REPLICATE_API_TOKEN is not set. Real video generation needs a Replicate account with billing/credits.")
    return {"Authorization": f"Bearer {settings.REPLICATE_API_TOKEN}", "Content-Type": "application/json"}


def run(model, inputs, timeout=600, on_poll=None):
    """Create a prediction and wait for it. Returns the first output URL."""
    headers = _headers()
    if ":" in model:  # "owner/name:version"
        url, body = f"{BASE}/predictions", {"version": model.split(":", 1)[1], "input": inputs}
    else:
        url, body = f"{BASE}/models/{model}/predictions", {"input": inputs}
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=60)
    except requests.RequestException:
        raise ProviderError("Could not reach the video provider. Please try again.")
    if resp.status_code in (401, 403):
        raise ProviderError("The video provider rejected the API token.")
    if resp.status_code == 402:
        raise ProviderError("The video provider says the account has no credit. Add billing/credit and try again.")
    if resp.status_code == 429:
        raise ProviderError("The video provider is rate-limiting requests. Please wait and retry.")
    if resp.status_code >= 400:
        log.warning("Replicate create error %s: %s", resp.status_code, resp.text[:400])
        raise ProviderError("The video provider rejected the request (check the model name and input fields).")
    prediction = resp.json()
    deadline = time.time() + timeout
    while prediction.get("status") not in ("succeeded", "failed", "canceled"):
        if time.time() > deadline:
            raise ProviderError("The video provider took too long. Please try again.")
        time.sleep(3)
        try:
            prediction = requests.get(prediction["urls"]["get"], headers=headers, timeout=60).json()
        except (requests.RequestException, KeyError, ValueError):
            continue
        if on_poll:
            on_poll(prediction.get("status"))
    if prediction["status"] != "succeeded":
        log.warning("Replicate prediction failed: %s", str(prediction.get("error"))[:400])
        raise ProviderError("The provider could not generate this video: " + str(prediction.get("error") or prediction["status"])[:200])
    output = prediction.get("output")
    if isinstance(output, list):
        output = output[0] if output else None
    if not isinstance(output, str):
        raise ProviderError("The provider returned no file.")
    return output


def download(url, max_mb=200):
    try:
        resp = requests.get(url, timeout=180)
        resp.raise_for_status()
    except requests.RequestException:
        raise ProviderError("Could not download the generated file from the provider.")
    if len(resp.content) > max_mb * 1024 * 1024:
        raise ProviderError("The generated file is unexpectedly large.")
    return resp.content


def env_json(name):
    import os

    raw = os.environ.get(name, "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else {}
    except ValueError:
        raise ProviderNotConfigured(f"{name} is not valid JSON.")
