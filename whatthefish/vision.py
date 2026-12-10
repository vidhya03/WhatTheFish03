"""Photo scan: identify the species from a fixed local list and score freshness.

With ANTHROPIC_API_KEY and WTF_VISION_MODEL set, the photo goes to a vision
model through the Anthropic Messages API. Without them (or without a photo),
the scan runs in demo mode: it trusts the species the fisherman declared and
returns a fixed, clearly labelled sample score, so judges can run everything
offline.
"""

import json
import os
import re
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"


def _prompt(species):
    lines = "\n".join(f'- "{s["key"]}": {s["english"]} ({s["tamil"]})' for s in species)
    return f"""You are checking a fish photo at a Chennai fishing harbour.

1. Identify the species. Choose ONLY from this list (key: English (Tamil)):
{lines}
If none fit, use "unknown".

2. Score freshness from 0 to 100 using visible signs only: clear bulging eyes,
bright red gills, shiny skin with tight scales, firm body, no dull or sunken areas.
95-100 = fresh, 90-94 = good, below 90 = not fresh.
Be strict: dull eyes, brown gills or soft flesh mean below 90.

Reply with JSON only, no other text:
{{"species_key": "...", "confidence": 0.0-1.0, "freshness": 0-100,
  "label": "fresh" | "good" | "not fresh", "reasons": ["short visible sign", "..."]}}"""


def _label(score):
    return "fresh" if score >= 95 else "good" if score >= 90 else "not fresh"


def demo_scan(declared_key):
    return {
        "mode": "demo",
        "species_key": declared_key,
        "confidence": 0.9,
        "freshness": 97,
        "label": "fresh",
        "reasons": [
            "No photo analysed, sample score shown",
            "Species taken from the fisherman's declaration",
        ],
    }


def ai_scan(image_b64, media_type, species):
    key = os.environ.get("ANTHROPIC_API_KEY")
    model = os.environ.get("WTF_VISION_MODEL")
    if not key or not model:
        raise RuntimeError("Set ANTHROPIC_API_KEY and WTF_VISION_MODEL to scan real photos.")
    body = {
        "model": model,
        "max_tokens": 400,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
                    {"type": "text", "text": _prompt(species)},
                ],
            }
        ],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    text = "".join(b.get("text", "") for b in data.get("content", []))
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise RuntimeError("The vision model did not return JSON.")
    out = json.loads(match.group(0))
    valid = {s["key"] for s in species}
    if out.get("species_key") not in valid:
        out["species_key"] = "unknown"
    score = max(0, min(100, int(out.get("freshness", 0))))
    return {
        "mode": "ai",
        "species_key": out["species_key"],
        "confidence": float(out.get("confidence", 0)),
        "freshness": score,
        "label": _label(score),
        "reasons": [str(r) for r in out.get("reasons", [])][:4],
    }


def ai_available():
    return bool(os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("WTF_VISION_MODEL"))
