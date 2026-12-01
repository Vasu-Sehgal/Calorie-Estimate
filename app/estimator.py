"""Nutrition estimation with the Claude API.

Only the food photo (re-encoded, so camera EXIF/GPS metadata is dropped), the
weight, the description and the house presets are sent. Names, dates and goals
never leave the server.
"""

import base64
import io
import json
import os

import anthropic
from PIL import Image, ImageOps

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("CLAUDE_EFFORT", "medium")  # low | medium | high
USE_FALLBACK = os.environ.get("CLAUDE_FALLBACK", "1") == "1"
MOCK = os.environ.get("ESTIMATOR_MOCK", "0") == "1"
MAX_IMAGE_EDGE = int(os.environ.get("MAX_IMAGE_EDGE", "1280"))


class EstimateError(Exception):
    pass


_num = {"type": "number"}
TOTALS_SCHEMA = {
    "type": "object",
    "properties": {
        "kcal": _num, "protein_g": _num, "carbs_g": _num, "fat_g": _num,
        "fibre_g": _num, "sugar_g": _num, "sodium_mg": _num,
    },
    "required": ["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"],
    "additionalProperties": False,
}
RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "grams": _num,
                    "kcal": _num,
                    "protein_g": _num,
                    "carbs_g": _num,
                    "fat_g": _num,
                },
                "required": ["name", "grams", "kcal", "protein_g", "carbs_g", "fat_g"],
                "additionalProperties": False,
            },
        },
        "totals": TOTALS_SCHEMA,
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "assumptions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["items", "totals", "confidence", "assumptions"],
    "additionalProperties": False,
}

BASE_SYSTEM = """You are a careful nutrition estimator for a home kitchen.

Method:
1. Identify each component of the food (from the photo and the description).
2. Split the stated weight across the components. The stated weight is measured
   on a scale and is authoritative: the item grams must add up to it.
3. Add the "hidden" ingredients you cannot see, such as cooking oil or ghee,
   sugar, salt, cream and nut pastes, using the household presets below. They
   describe how this kitchen actually cooks; prefer them over generic recipes.
   When a preset is given per pot or per pan, work out this plate's share from
   a typical pot yield and the plate weight.
4. Use standard food composition data (USDA FoodData Central, the Indian Food
   Composition Tables, McCance and Widdowson) for cooked foods.
5. Sodium comes mostly from added salt (1 g salt = 393 mg sodium) and sauces.
6. Round sensibly: kcal to the nearest 5, grams to 1 decimal, sodium to 10 mg.

List every assumption that moved the number by more than about 20 kcal, so the
person can correct it. Use "low" confidence when the dish is ambiguous or much
is hidden (curries, stuffed items), "high" only for simple, clearly visible food.
"""


def presets_context(presets, house_notes):
    lines = ["Household presets (how this kitchen cooks):"]
    cat = None
    for p in presets:
        if p["category"] != cat:
            cat = p["category"]
            lines.append(f"\n[{cat}]")
        amount = "" if not p["amount"] and not p["unit"] else f": {p['amount']:g} {p['unit']}".rstrip()
        note = f" ({p['note']})" if p["note"] else ""
        lines.append(f"- {p['label']}{amount}{note}")
    if house_notes.strip():
        lines.append("\nHouse notes:\n" + house_notes.strip())
    return "\n".join(lines)


def prepare_image(raw: bytes):
    """Return (stored_jpeg_bytes, api_jpeg_bytes). Re-encoding drops EXIF/GPS."""
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise EstimateError(f"Couldn't read that image: {e}") from e
    stored = img.copy()
    stored.thumbnail((1600, 1600))
    buf = io.BytesIO()
    stored.save(buf, "JPEG", quality=82)
    api = img.copy()
    api.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE))
    buf2 = io.BytesIO()
    api.save(buf2, "JPEG", quality=85)
    return buf.getvalue(), buf2.getvalue()


_client = None


def client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=3, timeout=180)
    return _client


def _call(system, content):
    if MOCK:
        return _mock(content)
    kwargs = dict(
        model=MODEL,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_config={
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": RESULT_SCHEMA},
        },
    )
    if USE_FALLBACK:
        kwargs["betas"] = ["server-side-fallback-2026-07-01"]
        kwargs["fallbacks"] = "default"
    try:
        resp = client().beta.messages.create(**kwargs)
    except anthropic.AuthenticationError as e:
        raise EstimateError("The Anthropic API key is missing or invalid. Check ANTHROPIC_API_KEY.") from e
    except anthropic.RateLimitError as e:
        raise EstimateError("Rate limited by the API. Try again in a minute.") from e
    except anthropic.BadRequestError as e:
        raise EstimateError(f"The API rejected the request: {e.message}") from e
    except anthropic.APIStatusError as e:
        raise EstimateError(f"The API returned an error ({e.status_code}). Try again.") from e
    except anthropic.APIConnectionError as e:
        raise EstimateError("Couldn't reach the Anthropic API. Is the server online?") from e

    if resp.stop_reason == "refusal":
        raise EstimateError("The model declined this request. Enter the values manually.")
    if resp.stop_reason == "max_tokens":
        raise EstimateError("The estimate was cut off. Try again.")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    try:
        result = json.loads(text)
    except json.JSONDecodeError as e:
        raise EstimateError("The model returned an unreadable answer. Try again.") from e
    result["model"] = resp.model
    return result


def estimate_plate(api_image, weight_g, description, slot, presets_text):
    content = []
    if api_image:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": base64.standard_b64encode(api_image).decode(),
            },
        })
    content.append({
        "type": "text",
        "text": (
            f"Estimate the nutrition of this plate.\n"
            f"Net food weight on the scale: {weight_g:g} g (plate already subtracted).\n"
            f"Meal: {slot}\n"
            f"Description: {description.strip() or '(none, use the photo)'}"
        ),
    })
    return _call(BASE_SYSTEM + "\n" + presets_text, content)


def estimate_pot(name, ingredients, cooked_weight_g, presets_text):
    content = [{
        "type": "text",
        "text": (
            "Estimate the nutrition of this WHOLE pot of home-cooked food. The "
            "ingredient list is what went into the pot (raw weights unless "
            "stated). The totals must be for the whole pot, and the items are the "
            "ingredients. Use the presets only for anything the list leaves out "
            "(e.g. salt or oil when not listed).\n"
            f"Dish: {name}\n"
            f"Cooked weight of the whole pot: {cooked_weight_g:g} g\n"
            f"Ingredients:\n{ingredients.strip()}"
        ),
    }]
    system = BASE_SYSTEM.replace(
        "the item grams must add up to it", "item grams are raw ingredient weights"
    )
    return _call(system + "\n" + presets_text, content)


def _mock(content):
    text = content[-1]["text"]
    import re

    m = re.search(r"weight[^:]*: ([\d.]+) g", text)
    w = float(m.group(1)) if m else 300
    k = w * 1.5
    return {
        "items": [
            {"name": "Mock food", "grams": w, "kcal": round(k), "protein_g": round(w * 0.05, 1),
             "carbs_g": round(w * 0.2, 1), "fat_g": round(w * 0.05, 1)},
        ],
        "totals": {"kcal": round(k), "protein_g": round(w * 0.05, 1), "carbs_g": round(w * 0.2, 1),
                   "fat_g": round(w * 0.05, 1), "fibre_g": round(w * 0.02, 1),
                   "sugar_g": round(w * 0.02, 1), "sodium_mg": round(w * 2)},
        "confidence": "medium",
        "assumptions": ["Mock estimator (ESTIMATOR_MOCK=1): numbers are placeholders."],
        "model": "mock",
    }
