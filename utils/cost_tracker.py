"""
Rough, approximate cost estimation shown before any paid stage runs. These
numbers are ballpark figures from public pricing pages at the time this was
written and WILL drift — the point is to catch "oops, 40,000 characters and
60 images" mistakes before they happen, not to be an invoice.

Always check current pricing:
  ElevenLabs: https://elevenlabs.io/pricing
  Google Imagen: https://ai.google.dev/gemini-api/docs/imagen
"""

# Rough $ per character for TTS — varies a lot by ElevenLabs plan tier.
# This is a conservative mid-tier estimate; check your actual plan.
ASSUMED_COST_PER_TTS_CHAR = 0.00022

# Rough $ per image at ~1024px+ via Imagen 3 (imagen-3.0-generate-002).
# Imagen 3 pricing is per image; check https://ai.google.dev/gemini-api/docs/imagen
# for current rates. The low/medium/high tiers below are retained for API
# compatibility with estimate_image_cost() callers — Imagen doesn't have a
# quality knob, so all tiers use the same estimate.
ASSUMED_COST_PER_IMAGE = {
    "low": 0.03,
    "medium": 0.03,
    "high": 0.03,
}


def estimate_narration_cost(total_characters):
    return round(total_characters * ASSUMED_COST_PER_TTS_CHAR, 2)


def estimate_image_cost(num_images, quality="medium"):
    per_image = ASSUMED_COST_PER_IMAGE.get(quality, ASSUMED_COST_PER_IMAGE["medium"])
    return round(num_images * per_image, 2)


def print_preflight_estimate(total_characters, num_images, quality="medium"):
    narration_cost = estimate_narration_cost(total_characters)
    image_cost = estimate_image_cost(num_images, quality)
    print("--- Rough pre-flight cost estimate (not an invoice) ---")
    print(f"  Narration: ~{total_characters:,} characters  ->  ~${narration_cost}")
    print(f"  Images:    ~{num_images} shots @ {quality}     ->  ~${image_cost}")
    print(f"  Estimated total: ~${round(narration_cost + image_cost, 2)}")
    print("  Check your provider dashboards for real, current pricing.")
    print("--------------------------------------------------------")
    return narration_cost + image_cost
