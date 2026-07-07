"""
Stage 7 — Generate images (paid: Google Imagen 3, billed per image)
Input:  projects/<name>/06_image_prompts/image_prompts.json
Output: projects/<name>/07_images/<shot_id>.png
        projects/<name>/07_images/thumbnails/<thumb_id>.png
        projects/<name>/07_images/image_manifest.json
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.image_client import generate_image
from utils.cost_tracker import estimate_image_cost
import config


def run(project_name, skip_existing=True):
    paths = project_paths(project_name)
    prompts = load_json(os.path.join(paths["image_prompts"], "image_prompts.json"))
    shot_prompts = prompts.get("shot_prompts", [])
    thumb_prompts = prompts.get("thumbnail_prompts", [])

    total_images = len(shot_prompts) + len(thumb_prompts)
    print(f"[stage7_images] {total_images} images -> "
          f"~${estimate_image_cost(total_images, config.IMAGE_QUALITY)} estimated "
          f"(check current Imagen pricing at ai.google.dev/gemini-api/docs/imagen)")

    shot_entries = []
    for sp in shot_prompts:
        out_path = os.path.join(paths["images"], f"{sp['shot_id']}.png")
        if skip_existing and os.path.exists(out_path):
            print(f"  {sp['shot_id']}: cached, skipping")
        else:
            generate_image(sp["prompt"], out_path)
            print(f"  {sp['shot_id']}: generated")
        shot_entries.append({"shot_id": sp["shot_id"], "image_file": os.path.relpath(out_path, paths["root"])})

    thumb_entries = []
    for tp in thumb_prompts:
        out_path = os.path.join(paths["thumbnails"], f"{tp['id']}.png")
        if skip_existing and os.path.exists(out_path):
            print(f"  thumbnail {tp['id']}: cached, skipping")
        else:
            generate_image(tp["prompt"], out_path, size="1536x1024")
            print(f"  thumbnail {tp['id']}: generated")
        thumb_entries.append({"id": tp["id"], "image_file": os.path.relpath(out_path, paths["root"])})

    manifest = {"shots": shot_entries, "thumbnails": thumb_entries}
    out_path = save_json(os.path.join(paths["images"], "image_manifest.json"), manifest)
    update_manifest(paths["root"], "images", "complete", {"image_count": len(shot_entries)})
    print(f"[stage7_images] -> {out_path}")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true", help="Regenerate images even if cached")
    args = parser.parse_args()
    run(args.project, skip_existing=not args.force)
