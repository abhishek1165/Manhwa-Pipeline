"""
ElevenLabs text-to-speech wrapper. Uses the plain REST endpoint via
`requests` (rather than the elevenlabs-python SDK) so the exact bytes
returned aren't dependent on SDK-version streaming/iterator behavior —
`response.content` is unambiguous.

Endpoint and parameters verified against ElevenLabs' current API docs
(elevenlabs.io/docs) as of the time this was written.
"""
import os
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.media_helpers import run_ffmpeg

BASE_URL = "https://api.elevenlabs.io/v1/text-to-speech"


def _split_into_chunks(text, max_chars):
    """Split on sentence boundaries so we never cut mid-word, keeping each
    chunk under ElevenLabs' per-request character cap."""
    if len(text) <= max_chars:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks, current = [], ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > max_chars and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _call_api(text, voice_id, model_id, retries=3):
    if not config.ELEVENLABS_API_KEY:
        raise RuntimeError("ELEVENLABS_API_KEY is not set. Add it to your .env file.")
    url = f"{BASE_URL}/{voice_id}"
    headers = {"xi-api-key": config.ELEVENLABS_API_KEY, "Content-Type": "application/json"}
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    last_error = None
    for attempt in range(retries):
        response = requests.post(url, headers=headers, json=payload, timeout=120)
        if response.status_code == 200:
            return response.content
        last_error = f"HTTP {response.status_code}: {response.text[:300]}"
        if response.status_code == 429:  # rate limited — back off and retry
            time.sleep(2 ** attempt)
            continue
        break
    raise RuntimeError(f"ElevenLabs TTS failed: {last_error}")


def synthesize(text, output_path, voice_id=None, model_id=None):
    """Synthesize `text` to `output_path` (.mp3). Long text is split at
    sentence boundaries and stitched back together with ffmpeg's concat
    demuxer so the output is a single continuous file either way."""
    voice_id = voice_id or config.ELEVENLABS_VOICE_ID
    model_id = model_id or config.ELEVENLABS_MODEL
    if not voice_id:
        raise RuntimeError("No ELEVENLABS_VOICE_ID set. Pick a voice_id from your ElevenLabs account.")

    chunks = _split_into_chunks(text, config.ELEVENLABS_MAX_CHARS_PER_CALL)

    if len(chunks) == 1:
        audio = _call_api(chunks[0], voice_id, model_id)
        with open(output_path, "wb") as f:
            f.write(audio)
        return output_path

    # Multiple chunks: synthesize each, then concatenate with ffmpeg.
    tmp_dir = output_path + "__parts"
    os.makedirs(tmp_dir, exist_ok=True)
    part_paths = []
    for i, chunk in enumerate(chunks):
        part_path = os.path.join(tmp_dir, f"part_{i:03d}.mp3")
        audio = _call_api(chunk, voice_id, model_id)
        with open(part_path, "wb") as f:
            f.write(audio)
        part_paths.append(part_path)

    concat_list_path = os.path.join(tmp_dir, "concat_list.txt")
    with open(concat_list_path, "w") as f:
        for p in part_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    run_ffmpeg(
        ["-f", "concat", "-safe", "0", "-i", concat_list_path, "-c", "copy", output_path],
        description="concatenate TTS chunks",
    )
    return output_path
