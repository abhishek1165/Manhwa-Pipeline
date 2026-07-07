"""
Stage 6 — Image prompts + thumbnail prompts
Input:  projects/<name>/05_shotlist/shot_list.json
        projects/<name>/02_notes/chapter_notes.json (for thumbnail hooks)
        projects/<name>/03_script/script.json (for the hook line)
Output: projects/<name>/06_image_prompts/image_prompts.json (+csv)

This is the last stage of "plan" mode — everything up to here is cheap
(LLM tokens only). Review shot_list.csv and image_prompts.csv here before
spending money on actual image/audio generation in "full" mode.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.io_helpers import project_paths, load_json, save_json, save_csv, update_manifest
from utils.llm_client import call_llm_json

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "schemas", "image_prompts.schema.json")) as f:
    IMAGE_PROMPTS_SCHEMA = json.load(f)
    IMAGE_PROMPTS_SCHEMA.pop("$schema", None)
    IMAGE_PROMPTS_SCHEMA.pop("title", None)

SYSTEM_PROMPT = f"""You are a concept artist writing prompts for an AI image generator. \
Given a list of shots (visual description + camera movement) and a fixed style bible, \
write one complete, self-contained image prompt per shot. ALWAYS include the style bible \
text in every prompt so every shot looks like it belongs to the same video. Reuse the \
exact same character/setting descriptors across shots that feature the same \
character/setting, to maximize visual consistency between independently-generated images. \
Also write 3 distinct thumbnail concepts from the chapter notes and script hook.

Style bible (include in every shot prompt): "{config.STYLE_BIBLE}"
"""


def run(project_name):
    paths = project_paths(project_name)
    shot_list = load_json(os.path.join(paths["shotlist"], "shot_list.json"))
    notes = load_json(os.path.join(paths["notes"], "chapter_notes.json"))
    script = load_json(os.path.join(paths["script"], "script.json"))

    shots_summary = [
        {"shot_id": s["shot_id"], "visual_description": s["visual_description"],
         "camera_movement": s["camera_movement"]}
        for s in shot_list["shots"]
    ]
    user_prompt = (
        f"Shots:\n{json.dumps(shots_summary, indent=2)}\n\n"
        f"Characters (for consistency): {json.dumps(notes.get('characters', []))}\n"
        f"Settings (for consistency): {json.dumps(notes.get('settings', []))}\n"
        f"Script hook (for thumbnail ideas): {script.get('hook', '')}\n"
        f"Working title: {script.get('working_title', '')}"
    )
    result = call_llm_json(SYSTEM_PROMPT, user_prompt, IMAGE_PROMPTS_SCHEMA, max_tokens=8192)

    json_path = save_json(os.path.join(paths["image_prompts"], "image_prompts.json"), result)
    csv_path = save_csv(
        os.path.join(paths["image_prompts"], "image_prompts.csv"),
        result.get("shot_prompts", []),
        fieldnames=["shot_id", "prompt", "negative_prompt", "aspect_ratio"],
    )
    update_manifest(paths["root"], "image_prompts", "complete",
                     {"shot_prompt_count": len(result.get("shot_prompts", [])),
                      "thumbnail_concept_count": len(result.get("thumbnail_prompts", []))})
    print(f"[stage6_image_prompts] {len(result.get('shot_prompts', []))} shot prompts, "
          f"{len(result.get('thumbnail_prompts', []))} thumbnail concepts -> {json_path}")
    print(f"[stage6_image_prompts] CSV for review -> {csv_path}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    run(args.project)
