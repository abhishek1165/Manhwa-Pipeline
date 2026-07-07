"""
Stage 3 — YouTube script
Input:  projects/<name>/02_notes/chapter_notes.json
Output: projects/<name>/03_script/script.json (segmented narration, original voice)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.llm_client import call_llm_json, COPYRIGHT_SAFE_INSTRUCTIONS

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "schemas", "script.schema.json")) as f:
    SCRIPT_SCHEMA = json.load(f)
    SCRIPT_SCHEMA.pop("$schema", None)
    SCRIPT_SCHEMA.pop("title", None)

SYSTEM_PROMPT = f"""You are a YouTube scriptwriter for a books/story-discussion channel. \
Turn the given chapter notes into a spoken narration script broken into short segments \
(each segment = a few sentences a narrator would say in one breath, roughly 10-25 seconds \
of speech). Open with a strong hook. Write in an engaging, conversational voice — this is \
commentary and storytelling ABOUT the chapter, not a recitation of it.

{COPYRIGHT_SAFE_INSTRUCTIONS}
"""


def run(project_name, target_minutes=None):
    paths = project_paths(project_name)
    notes = load_json(os.path.join(paths["notes"], "chapter_notes.json"))

    length_hint = f" Aim for roughly {target_minutes} minutes of spoken narration total." if target_minutes else ""
    user_prompt = (
        f"Chapter notes:\n{json.dumps(notes, indent=2)}\n\n"
        f"Write the segmented narration script.{length_hint}"
    )
    script = call_llm_json(SYSTEM_PROMPT, user_prompt, SCRIPT_SCHEMA, max_tokens=8192)

    # Overwrite the LLM's est_duration_sec with a deterministic estimate
    # (~2.5 words/sec spoken pace). This is what plan-mode shot timing uses
    # before any real narration audio exists — it needs to be consistent,
    # not just plausible-looking.
    for seg in script.get("segments", []):
        word_count = len(seg["narration_text"].split())
        seg["est_duration_sec"] = round(word_count / 2.5, 2)

    out_path = save_json(os.path.join(paths["script"], "script.json"), script)
    update_manifest(paths["root"], "script", "complete", {"segment_count": len(script.get("segments", []))})
    print(f"[stage3_script] {len(script.get('segments', []))} segments -> {out_path}")
    return script


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--target-minutes", type=float, default=None)
    args = parser.parse_args()
    run(args.project, args.target_minutes)
