"""
Image generation client for the pipeline.

Structured so the original OpenAI implementation is commented out directly
above its Imagen replacement. To switch back to OpenAI:
  - Uncomment the # ORIGINAL block
  - Comment out the # NEW block beneath it
  - Restore OPENAI_API_KEY in config.py and .env
  - Set IMAGE_MODEL=gpt-image-1 in config.py (or .env)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# ---------------------------------------------------------------------------
# IMPORTS & CONSTANTS
# ---------------------------------------------------------------------------

# --- ORIGINAL (OpenAI REST endpoint) ---
# import base64
# import requests
# _OPENAI_URL = "https://api.openai.com/v1/images/generations"

# --- NEW (Google Gemini / Imagen 3) ---
from google import genai
from google.genai import types

_client = None


# ---------------------------------------------------------------------------
# _get_client()  [Gemini only — OpenAI used no persistent client]
# ---------------------------------------------------------------------------

# --- NEW ---
def _get_client():
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


# ---------------------------------------------------------------------------
# _size_to_aspect_ratio()  [Gemini only — OpenAI used raw pixel dimensions]
# ---------------------------------------------------------------------------

# --- NEW ---
def _size_to_aspect_ratio(size_str):
    """Convert legacy 'WxH' strings to the nearest Imagen aspect ratio.
    Imagen 3 supports: '1:1', '3:4', '4:3', '9:16', '16:9'
    """
    if not size_str or "x" not in size_str.lower():
        return "16:9"  # default widescreen
    try:
        w, h = (int(x) for x in size_str.lower().split("x"))
        ratio = w / h
        candidates = {
            "1:1": 1.0,
            "4:3": 4 / 3,
            "3:4": 3 / 4,
            "16:9": 16 / 9,
            "9:16": 9 / 16,
        }
        return min(candidates, key=lambda k: abs(candidates[k] - ratio))
    except (ValueError, ZeroDivisionError):
        return "16:9"


# ---------------------------------------------------------------------------
# generate_image()
# ---------------------------------------------------------------------------

# --- ORIGINAL (OpenAI gpt-image-1 / gpt-image-2) ---
# def generate_image(prompt, output_path, size=None, quality=None, retries=3):
#     """Generate one image via OpenAI and save to output_path (.png)."""
#     if not config.OPENAI_API_KEY:
#         raise RuntimeError("OPENAI_API_KEY is not set. Add it to your .env file.")
#     headers = {
#         "Authorization": f"Bearer {config.OPENAI_API_KEY}",
#         "Content-Type": "application/json",
#     }
#     payload = {
#         "model": config.IMAGE_MODEL,            # gpt-image-1 or gpt-image-2
#         "prompt": prompt,
#         "size": size or config.IMAGE_SIZE,       # e.g. "1536x1024"
#         "quality": quality or config.IMAGE_QUALITY,  # low | medium | high
#     }
#     last_error = None
#     for attempt in range(retries):
#         response = requests.post(_OPENAI_URL, headers=headers, json=payload, timeout=180)
#         if response.status_code == 200:
#             b64_data = response.json()["data"][0]["b64_json"]
#             with open(output_path, "wb") as f:
#                 f.write(base64.b64decode(b64_data))
#             return output_path
#         last_error = f"HTTP {response.status_code}: {response.text[:400]}"
#         if response.status_code in (429, 500, 502, 503):
#             time.sleep((2 ** attempt) + 1)
#             continue
#         break
#     raise RuntimeError(f"Image generation failed: {last_error}")

# --- NEW (Google Imagen 3) ---
def generate_image(prompt, output_path, size=None, quality=None, retries=3):
    """Generate one image via Imagen 3 and save to output_path (.png).
    `size` accepts legacy 'WxH' strings — converted to aspect ratio internally.
    `quality` is accepted for API compatibility but Imagen has no quality knob."""
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")

    client = _get_client()
    aspect_ratio = _size_to_aspect_ratio(size or config.IMAGE_SIZE)

    last_error = None
    for attempt in range(retries):
        try:
            response = client.models.generate_images(
                model=config.IMAGE_MODEL,       # imagen-3.0-generate-002
                prompt=prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    aspect_ratio=aspect_ratio,  # e.g. "16:9"
                    output_mime_type="image/png",
                ),
            )
            if response.generated_images:
                image_bytes = response.generated_images[0].image.image_bytes
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(image_bytes)
                return output_path
            last_error = "No images returned by Imagen API"
        except Exception as e:
            last_error = str(e)
            if "429" in last_error or "500" in last_error or "503" in last_error:
                time.sleep((2 ** attempt) + 1)
                continue
            break

    raise RuntimeError(f"Image generation failed after {retries} attempts: {last_error}")
