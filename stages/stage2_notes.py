"""
Stage 2 — Structured chapter notes (a.k.a. "AI identifies scenes")
Input:  projects/<name>/01_raw_text/raw_text.json
Output: projects/<name>/02_notes/chapter_notes.json
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.llm_client import call_llm_json, COPYRIGHT_SAFE_INSTRUCTIONS

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "schemas", "chapter_notes.schema.json")) as f:
    import json
    NOTES_SCHEMA = json.load(f)
    NOTES_SCHEMA.pop("$schema", None)
    NOTES_SCHEMA.pop("title", None)

SYSTEM_PROMPT = f"""You are a development editor helping a content creator plan a \
YouTube video ABOUT a book chapter — not a reading of it. Break the chapter down into \
structured notes a scriptwriter can work from: a short original summary, the ordered \
story beats, characters, settings, and themes.

{COPYRIGHT_SAFE_INSTRUCTIONS}
"""


def run(project_name):
    paths = project_paths(project_name)
    raw = load_json(os.path.join(paths["raw_text"], "raw_text.json"))

    user_prompt = (
        f"Here is the extracted chapter text ({raw['word_count']} words):\n\n"
        f"{raw['full_text']}\n\n"
        "Produce structured notes per the schema."
    )
    notes = call_llm_json(SYSTEM_PROMPT, user_prompt, NOTES_SCHEMA)

    out_path = save_json(os.path.join(paths["notes"], "chapter_notes.json"), notes)
    update_manifest(paths["root"], "notes", "complete", {"beat_count": len(notes.get("key_beats", []))})
    print(f"[stage2_notes] {len(notes.get('key_beats', []))} beats -> {out_path}")
    return notes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    run(args.project)
