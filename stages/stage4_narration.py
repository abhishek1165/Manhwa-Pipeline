"""
Stage 4 — Narration audio (paid: ElevenLabs, billed per character)
Input:  projects/<name>/03_script/script.json
Output: projects/<name>/04_narration/audio/<segment_id>.mp3
        projects/<name>/04_narration/narration_manifest.json (real durations!)

Real durations matter downstream: stage 5 times the shot list against actual
audio length rather than a word-count guess.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.media_helpers import get_duration_seconds
from utils.tts_client import synthesize
from utils.cost_tracker import estimate_narration_cost


def run(project_name, skip_existing=True):
    paths = project_paths(project_name)
    script = load_json(os.path.join(paths["script"], "script.json"))

    total_chars = sum(len(seg["narration_text"]) for seg in script["segments"])
    print(f"[stage4_narration] ~{total_chars:,} characters -> "
          f"~${estimate_narration_cost(total_chars)} estimated (check current ElevenLabs pricing)")

    manifest_entries = []
    total_duration = 0.0
    for seg in script["segments"]:
        audio_path = os.path.join(paths["narration_audio"], f"{seg['id']}.mp3")
        if skip_existing and os.path.exists(audio_path):
            print(f"  {seg['id']}: cached, skipping")
        else:
            synthesize(seg["narration_text"], audio_path)
            print(f"  {seg['id']}: synthesized")

        duration = get_duration_seconds(audio_path)
        total_duration += duration
        manifest_entries.append({
            "id": seg["id"],
            "audio_file": os.path.relpath(audio_path, paths["root"]),
            "duration_sec": round(duration, 3),
            "characters": len(seg["narration_text"]),
        })

    manifest = {
        "segments": manifest_entries,
        "total_duration_sec": round(total_duration, 3),
        "total_characters": total_chars,
    }
    out_path = save_json(os.path.join(paths["narration"], "narration_manifest.json"), manifest)
    update_manifest(paths["root"], "narration", "complete", {"total_duration_sec": manifest["total_duration_sec"]})
    print(f"[stage4_narration] {manifest['total_duration_sec']}s total -> {out_path}")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true", help="Regenerate audio even if cached")
    args = parser.parse_args()
    run(args.project, skip_existing=not args.force)
