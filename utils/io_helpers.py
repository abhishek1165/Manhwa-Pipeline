"""
Folder layout, JSON/CSV read-write, and the per-project manifest.json that
tracks which stages are done and whether a human has approved final render.
"""
import csv
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

MANIFEST_NAME = "manifest.json"


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def project_paths(project_name):
    """Create (if needed) and return every folder a project uses. Stage
    scripts call this once at the top of main() to get consistent paths."""
    root = os.path.join(config.PROJECTS_DIR, project_name)
    paths = {
        "root": root,
        "source": os.path.join(root, "00_source"),
        "raw_text": os.path.join(root, "01_raw_text"),
        "notes": os.path.join(root, "02_notes"),
        "script": os.path.join(root, "03_script"),
        "narration": os.path.join(root, "04_narration"),
        "narration_audio": os.path.join(root, "04_narration", "audio"),
        "shotlist": os.path.join(root, "05_shotlist"),
        "image_prompts": os.path.join(root, "06_image_prompts"),
        "images": os.path.join(root, "07_images"),
        "thumbnails": os.path.join(root, "07_images", "thumbnails"),
        "clips": os.path.join(root, "08_clips"),
        "final": os.path.join(root, "09_final"),
        "metadata": os.path.join(root, "10_metadata"),
    }
    for p in paths.values():
        ensure_dir(p)
    return paths


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path


def save_csv(path, rows, fieldnames):
    """rows: list of dicts. Written alongside the JSON version of the same
    stage so shot lists / prompt lists can be reviewed and edited in a
    spreadsheet, then re-imported (see utils/io_helpers.load_csv)."""
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def load_csv(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_manifest(project_root):
    path = os.path.join(project_root, MANIFEST_NAME)
    if os.path.exists(path):
        return load_json(path)
    return {
        "project": os.path.basename(project_root),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "approved": False,
        "stages": {},
    }


def update_manifest(project_root, stage, status, extra=None):
    manifest = load_manifest(project_root)
    entry = {"status": status, "updated_at": datetime.now(timezone.utc).isoformat()}
    if extra:
        entry.update(extra)
    manifest["stages"][stage] = entry
    save_json(os.path.join(project_root, MANIFEST_NAME), manifest)
    return manifest


def set_approved(project_root, approved=True):
    manifest = load_manifest(project_root)
    manifest["approved"] = approved
    save_json(os.path.join(project_root, MANIFEST_NAME), manifest)
    return manifest


def stage_is_complete(project_root, stage):
    manifest = load_manifest(project_root)
    return manifest["stages"].get(stage, {}).get("status") == "complete"


def is_approved(project_root):
    return load_manifest(project_root).get("approved", False)
