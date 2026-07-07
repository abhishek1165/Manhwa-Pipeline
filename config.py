"""
Central configuration for the pipeline. Everything that might change between
projects or providers lives here so stage scripts never hardcode a key, model
name, or path.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# --- API keys (set these in .env, never hardcode) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
# --- ORIGINAL KEYS (commented out — uncomment to switch back) ---
# GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
# ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")  # Claude LLM
# OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY")      # OpenAI image generation
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")

# --- Models ---
# Groq LLM: llama-3.3-70b-versatile is fast and powerful.
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
# Groq Vision Model (for stage1 fallback if needed)
GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "llama-3.2-11b-vision-preview")
# ORIGINAL: LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")
# ORIGINAL: LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5")  # Anthropic Claude
LLM_MAX_TOKENS = 4096

# ElevenLabs: eleven_multilingual_v2 is the stable documented default.
# eleven_v3 is the most expressive model if your account has access;
# eleven_flash_v2_5 is cheaper/faster with a quality tradeoff.
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")
ELEVENLABS_MAX_CHARS_PER_CALL = 4500  # ElevenLabs hard-caps requests at 5000

# Imagen: imagen-3.0-generate-002 is Imagen 3, broadly available via Gemini API.
# Uses the same GEMINI_API_KEY as the LLM stages — no separate OpenAI account needed.
# IMAGE_SIZE is kept for compatibility; it is converted to an aspect ratio internally
# (Imagen uses '16:9', '1:1', '4:3', '3:4', '9:16' — not pixel dimensions).
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "imagen-3.0-generate-002")
# ORIGINAL: IMAGE_MODEL = os.getenv("IMAGE_MODEL", "gpt-image-1")   # OpenAI
IMAGE_SIZE = os.getenv("IMAGE_SIZE", "1536x1024")  # converted to '16:9' aspect ratio
IMAGE_QUALITY = os.getenv("IMAGE_QUALITY", "medium")  # low | medium | high (informational)

# --- Visual style bible ---
# Prepended to every image prompt so shots look like they belong to the same
# video instead of ten unrelated AI images. Edit this to match your channel's
# look. This is also your main lever for "not photorealistic" — see the
# disclosure note in README.md about why that matters.
STYLE_BIBLE = (
    "Consistent digital illustration style (not photorealistic), warm cinematic "
    "lighting, painterly texture, widescreen composition, muted cohesive color "
    "palette, consistent character designs across scenes."
)

# --- Paths ---
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECTS_DIR = os.path.join(PROJECT_ROOT, "projects")
SCHEMAS_DIR = os.path.join(PROJECT_ROOT, "schemas")

# --- Pipeline behavior ---
# "plan"  = stop after image_prompts. Cheap (LLM tokens only), nothing rendered.
#           Best for reviewing structure/voice before spending on TTS/images.
# "full"  = run every stage, including paid rendering stages.
DEFAULT_MODE = "plan"

STAGE_ORDER = [
    "extract", "notes", "script", "narration",
    "shotlist", "image_prompts", "images",
    "motion", "assemble", "metadata",
]
# "plan" mode skips every paid/rendering stage. shotlist still runs in plan
# mode, but times itself off estimated (word-count) durations instead of real
# narration audio — see stage5_shotlist.py. Re-run in "full" mode later and
# shotlist automatically re-times itself against the real audio it finds.
PLAN_MODE_SKIP_STAGES = {"narration", "images", "motion", "assemble", "metadata"}

# Final assembly (stage9) refuses to run unless the project manifest has
# "approved": true. Flip it with: python run_pipeline.py --project X --approve
REQUIRE_APPROVAL_FOR_ASSEMBLY = True

# Output video canvas — shots are cropped/padded to this regardless of the
# source image's native aspect ratio (see utils/media_helpers.py).
VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
VIDEO_FPS = 30
