"""
Stage 5 — Shot list
Input:  projects/<name>/03_script/script.json
        projects/<name>/04_narration/narration_manifest.json (real durations)
Output: projects/<name>/05_shotlist/shot_list.json
        projects/<name>/05_shotlist/shot_list.csv  (same data, spreadsheet-friendly)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, save_csv, update_manifest
from utils.llm_client import call_llm_json

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "schemas", "shot_list.schema.json")) as f:
    SHOT_LIST_SCHEMA = json.load(f)
    SHOT_LIST_SCHEMA.pop("$schema", None)
    SHOT_LIST_SCHEMA.pop("title", None)

SYSTEM_PROMPT = """You are a storyboard artist breaking narration into shots for an \
illustrated (not live-action) YouTube video. For the given segment, split its narration \
into 1-4 shots that together fill EXACTLY the segment's real duration. Each shot needs a \
plain-language visual description suitable for an AI image generator, and a camera \
movement. Prefer variety (don't make every shot a slow zoom-in)."""


def _normalize_durations(shots, target_total):
    """The LLM's per-shot durations rarely sum to exactly the real segment
    duration — rescale proportionally so shot_list durations are always
    internally consistent with the actual audio."""
    current_total = sum(s["duration_sec"] for s in shots)
    if current_total <= 0:
        return shots
    scale = target_total / current_total
    running = 0.0
    for s in shots:
        s["duration_sec"] = round(s["duration_sec"] * scale, 2)
        s["start_sec"] = round(running, 2)
        running += s["duration_sec"]
    return shots


def run(project_name):
    paths = project_paths(project_name)
    script = load_json(os.path.join(paths["script"], "script.json"))

    narration_path = os.path.join(paths["narration"], "narration_manifest.json")
    if os.path.exists(narration_path):
        narration = load_json(narration_path)
        duration_by_seg = {s["id"]: s["duration_sec"] for s in narration["segments"]}
        timing_source = "real narration audio"
    else:
        # Plan mode: no TTS has been generated yet. Time shots off the
        # deterministic word-count estimate from stage3 instead. Re-running
        # this stage after stage4 has produced real audio will pick up real
        # durations automatically.
        duration_by_seg = {s["id"]: s["est_duration_sec"] for s in script["segments"]}
        timing_source = "estimated duration (no narration audio yet)"
    print(f"[stage5_shotlist] timing shots against: {timing_source}")

    all_shots = []
    shot_counter = 1
    for seg in script["segments"]:
        seg_duration = duration_by_seg.get(seg["id"], seg.get("est_duration_sec", 10))
        user_prompt = (
            f"Segment id: {seg['id']}\n"
            f"Real audio duration: {seg_duration} seconds\n"
            f"Narration: {seg['narration_text']}"
        )
        result = call_llm_json(SYSTEM_PROMPT, user_prompt, SHOT_LIST_SCHEMA)
        shots = result.get("shots", [])
        for s in shots:
            s["shot_id"] = f"shot_{shot_counter:03d}"
            s["segment_id"] = seg["id"]
            s.setdefault("narration_snippet", "")
            shot_counter += 1
        shots = _normalize_durations(shots, seg_duration)
        all_shots.extend(shots)
        print(f"  {seg['id']}: {len(shots)} shots ({seg_duration}s)")

    shot_list = {"shots": all_shots}
    json_path = save_json(os.path.join(paths["shotlist"], "shot_list.json"), shot_list)
    csv_path = save_csv(
        os.path.join(paths["shotlist"], "shot_list.csv"),
        all_shots,
        fieldnames=["shot_id", "segment_id", "start_sec", "duration_sec",
                    "visual_description", "camera_movement", "narration_snippet"],
    )
    update_manifest(paths["root"], "shotlist", "complete", {"shot_count": len(all_shots)})
    print(f"[stage5_shotlist] {len(all_shots)} shots -> {json_path} / {csv_path}")
    return shot_list


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    run(args.project)
