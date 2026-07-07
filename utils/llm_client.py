"""
LLM client for the pipeline.

Structured so every original implementation is commented out directly above
its replacement. To switch providers, uncomment the OLD block and comment
out the NEW block beneath it, then update config.py and requirements.txt.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# ---------------------------------------------------------------------------
# IMPORTS & CLIENT
# ---------------------------------------------------------------------------

# --- ORIGINAL (Google Gemini) ---
# from google import genai
# from google.genai import types
# _client = None

# --- ORIGINAL ORIGINAL (Anthropic / Claude) ---
# from anthropic import Anthropic
# _client = None

# --- NEW (Groq — free tier, no card needed) ---
from groq import Groq
_client = None


# ---------------------------------------------------------------------------
# _get_client()
# ---------------------------------------------------------------------------

# --- ORIGINAL (Gemini) ---
# def _get_client():
#     global _client
#     if _client is None:
#         if not config.GEMINI_API_KEY:
#             raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")
#         _client = genai.Client(api_key=config.GEMINI_API_KEY)
#     return _client

# --- ORIGINAL ORIGINAL (Anthropic) ---
# def _get_client():
#     global _client
#     if _client is None:
#         if not config.ANTHROPIC_API_KEY:
#             raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")
#         _client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
#     return _client

# --- NEW (Groq) ---
def _get_client():
    global _client
    if _client is None:
        if not config.GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not set. Add it to your .env file.")
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


# ---------------------------------------------------------------------------
# call_llm_text()
# ---------------------------------------------------------------------------

# --- ORIGINAL (Gemini) ---
# def call_llm_text(system_prompt, user_prompt, max_tokens=None, model=None):
#     client = _get_client()
#     response = client.models.generate_content(
#         model=model or config.LLM_MODEL,
#         contents=user_prompt,
#         config=types.GenerateContentConfig(
#             system_instruction=system_prompt,
#             max_output_tokens=max_tokens or config.LLM_MAX_TOKENS,
#         ),
#     )
#     return response.text

# --- ORIGINAL ORIGINAL (Anthropic) ---
# def call_llm_text(system_prompt, user_prompt, max_tokens=None, model=None):
#     client = _get_client()
#     response = client.messages.create(
#         model=model or config.LLM_MODEL,
#         max_tokens=max_tokens or config.LLM_MAX_TOKENS,
#         system=system_prompt,
#         messages=[{"role": "user", "content": user_prompt}],
#     )
#     return "".join(block.text for block in response.content if block.type == "text")

# --- NEW (Groq) ---
def call_llm_text(system_prompt, user_prompt, max_tokens=None, model=None):
    """Plain text generation — use for the narration script itself, where you
    want prose, not a JSON structure."""
    client = _get_client()
    response = client.chat.completions.create(
        model=model or config.LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=max_tokens or config.LLM_MAX_TOKENS,
    )
    return response.choices[0].message.content


# ---------------------------------------------------------------------------
# call_llm_json()
# ---------------------------------------------------------------------------

# --- ORIGINAL (Gemini) ---
# def call_llm_json(system_prompt, user_prompt, schema, tool_name="emit_structured_output",
#                    max_tokens=None, model=None):
#     client = _get_client()
#     schema_instruction = (
#         f"\n\nYou MUST return ONLY a valid JSON object that matches this schema exactly. "
#         f"Do not omit required fields. No markdown fences, no commentary — raw JSON only.\n"
#         f"Schema: {json.dumps(schema, indent=2)}"
#     )
#     response = client.models.generate_content(
#         model=model or config.LLM_MODEL,
#         contents=user_prompt,
#         config=types.GenerateContentConfig(
#             system_instruction=system_prompt + schema_instruction,
#             max_output_tokens=max_tokens or config.LLM_MAX_TOKENS,
#             response_mime_type="application/json",
#         ),
#     )
#     text = response.text.strip()
#     if text.startswith("```"):
#         text = text.split("```")[1]
#         if text.startswith("json"):
#             text = text[4:]
#         text = text.strip()
#     return json.loads(text)

# --- ORIGINAL ORIGINAL (Anthropic) ---
# def call_llm_json(system_prompt, user_prompt, schema, tool_name="emit_structured_output",
#                    max_tokens=None, model=None):
#     client = _get_client()
#     tool = {
#         "name": tool_name,
#         "description": "Return the requested data in exactly this structure. Do not omit required fields.",
#         "input_schema": schema,
#     }
#     response = client.messages.create(
#         model=model or config.LLM_MODEL,
#         max_tokens=max_tokens or config.LLM_MAX_TOKENS,
#         system=system_prompt,
#         tools=[tool],
#         tool_choice={"type": "tool", "name": tool_name},
#         messages=[{"role": "user", "content": user_prompt}],
#     )
#     for block in response.content:
#         if block.type == "tool_use":
#             return block.input
#     raise ValueError("Claude did not return a tool_use block — check your schema and prompt.")

# --- NEW (Groq) ---
def call_llm_json(system_prompt, user_prompt, schema, tool_name="emit_structured_output",
                   max_tokens=None, model=None):
    """Force Groq to return data matching `schema`. Uses Groq's JSON mode
    (response_format json_object) which guarantees valid JSON output."""
    client = _get_client()

    schema_instruction = (
        f"\n\nReturn ONLY a valid JSON object matching this schema exactly. "
        f"Do not omit required fields. No extra keys, no markdown fences.\n"
        f"Schema: {json.dumps(schema, indent=2)}"
    )

    response = client.chat.completions.create(
        model=model or config.LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt + schema_instruction},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=max_tokens or config.LLM_MAX_TOKENS,
        response_format={"type": "json_object"},
    )

    return json.loads(response.choices[0].message.content)


# ---------------------------------------------------------------------------
# call_llm_vision_text()
# ---------------------------------------------------------------------------

# --- ORIGINAL (Gemini) ---
# def call_llm_vision_text(image_path, prompt, max_tokens=2048, model=None):
#     import base64
#     client = _get_client()
#     media_type = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
#     with open(image_path, "rb") as f:
#         encoded = base64.standard_b64encode(f.read()).decode("utf-8")
#     response = client.models.generate_content(
#         model=model or config.LLM_MODEL,
#         contents=[
#             types.Part.from_bytes(data=base64.b64decode(encoded), mime_type=media_type),
#             types.Part.from_text(text=prompt),
#         ],
#         config=types.GenerateContentConfig(max_output_tokens=max_tokens),
#     )
#     return response.text

# --- ORIGINAL ORIGINAL (Anthropic) ---
# def call_llm_vision_text(image_path, prompt, max_tokens=2048, model=None):
#     import base64
#     client = _get_client()
#     media_type = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
#     with open(image_path, "rb") as f:
#         encoded = base64.standard_b64encode(f.read()).decode("utf-8")
#     response = client.messages.create(
#         model=model or config.LLM_MODEL,
#         max_tokens=max_tokens,
#         messages=[{"role": "user", "content": [
#             {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": encoded}},
#             {"type": "text", "text": prompt},
#         ]}],
#     )
#     return "".join(block.text for block in response.content if block.type == "text")

# --- NEW (Groq — uses llama-3.2-11b-vision-preview for OCR) ---
def call_llm_vision_text(image_path, prompt, max_tokens=2048, model=None):
    """Send a rasterized scanned PDF page to Groq's vision model for OCR.
    Uses llama-3.2-11b-vision-preview (free) regardless of the main LLM_MODEL
    since not all Groq models support vision input."""
    import base64
    client = _get_client()

    media_type = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
    with open(image_path, "rb") as f:
        encoded = base64.standard_b64encode(f.read()).decode("utf-8")

    response = client.chat.completions.create(
        model=config.GROQ_VISION_MODEL,   # vision-capable model
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{media_type};base64,{encoded}"},
                },
                {"type": "text", "text": prompt},
            ],
        }],
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content


# ---------------------------------------------------------------------------
# Shared prompt instructions
# ---------------------------------------------------------------------------

COPYRIGHT_SAFE_INSTRUCTIONS = (
    "Paraphrase and synthesize; do not copy sentences or extended phrases "
    "verbatim from the source material. If you quote directly, keep any "
    "single quotation under 10 words. Write original commentary, analysis, "
    "or narration in a distinct voice — the goal is a transformative "
    "discussion of the material, not a retelling that lifts its expression."
)
