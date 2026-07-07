"""
Stage 10 — Metadata (title, description, hashtags, tags, YouTube chapters)
Input:  projects/<name>/02_notes/chapter_notes.json
        projects/<name>/03_script/script.json
        projects/<name>/04_narration/narration_manifest.json (real durations -> real timestamps)
Output: projects/<name>/10_metadata/metadata.json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.llm_client import call_llm_json

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "schemas", "metadata.schema.json")) as f:
    METADATA_SCHEMA = json.load(f)
    METADATA_SCHEMA.pop("$schema", None)
    METADATA_SCHEMA.pop("title", None)

SYSTEM_PROMPT = """You are a YouTube SEO specialist for a books/story-discussion channel. \
Write titles, a description, hashtags, and search tags for this video. The description \
should read as original commentary/discussion of the source chapter, not imply it IS the \
chapter. Do not fabricate the video's runtime or claim things not in the provided notes."""


def _format_timestamp(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:d}:{s:02d}"


def run(project_name):
    paths = project_paths(project_name)
    notes = load_json(os.path.join(paths["notes"], "chapter_notes.json"))
    script = load_json(os.path.join(paths["script"], "script.json"))
    narration = load_json(os.path.join(paths["narration"], "narration_manifest.json"))

    # Real cumulative timestamps per segment, for YouTube chapter markers.
    cursor = 0.0
    computed_chapters = []
    duration_by_seg = {s["id"]: s["duration_sec"] for s in narration["segments"]}
    for seg in script["segments"]:
        label = seg.get("section_type", "segment").replace("_", " ").title()
        computed_chapters.append(f"{_format_timestamp(cursor)} - {label}")
        cursor += duration_by_seg.get(seg["id"], 0)

    user_prompt = (
        f"Working title: {script.get('working_title', '')}\n"
        f"Summary: {notes.get('summary', '')}\n"
        f"Themes: {notes.get('themes', [])}\n"
        f"Hook line: {script.get('hook', '')}\n"
        f"Total runtime: {_format_timestamp(cursor)}\n\n"
        "Write titles/description/hashtags/tags. For youtube_chapters, use exactly "
        f"these computed timestamps with your own short labels: {computed_chapters}"
    )
    metadata = call_llm_json(SYSTEM_PROMPT, user_prompt, METADATA_SCHEMA)

    out_path = save_json(os.path.join(paths["metadata"], "metadata.json"), metadata)
    update_manifest(paths["root"], "metadata", "complete", {})
    print(f"[stage10_metadata] -> {out_path}")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    run(args.project)
