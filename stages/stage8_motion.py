"""
Stage 8 — Motion effects ("apply motion effects automatically")
Input:  projects/<name>/07_images/image_manifest.json
        projects/<name>/05_shotlist/shot_list.json (duration + camera_movement per shot)
Output: projects/<name>/08_clips/<shot_id>.mp4 (silent clips)
        projects/<name>/08_clips/clip_manifest.json

Uses ffmpeg's zoompan filter directly rather than a Python video library —
see utils/media_helpers.py for why. Each still is first cover-cropped to the
target canvas aspect ratio (so nothing gets stretched), rendered at 2x
resolution into zoompan (reduces the jitter zoompan is known for at 1:1),
then output at the final canvas size.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.io_helpers import project_paths, load_json, save_json, update_manifest
from utils.media_helpers import run_ffmpeg

ZOOM_SPEED = 0.0015
ZOOM_MAX = 1.4
PAN_ZOOM_LEVEL = 1.3


def _build_zoompan_expr(camera_movement, total_frames):
    frames_denom = max(total_frames - 1, 1)
    if camera_movement == "zoom_in":
        z = f"min(zoom+{ZOOM_SPEED},{ZOOM_MAX})"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif camera_movement == "zoom_out":
        z = f"if(eq(on,0),{ZOOM_MAX},max(1.0,zoom-{ZOOM_SPEED}))"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif camera_movement == "pan_left":
        z = f"{PAN_ZOOM_LEVEL}"
        x, y = f"(iw-iw/zoom)*(1-on/{frames_denom})", "ih/2-(ih/zoom/2)"
    elif camera_movement == "pan_right":
        z = f"{PAN_ZOOM_LEVEL}"
        x, y = f"(iw-iw/zoom)*(on/{frames_denom})", "ih/2-(ih/zoom/2)"
    else:  # static — nearly still, avoids a completely dead frame
        z = f"min(zoom+{ZOOM_SPEED/3},1.05)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    return z, x, y


def render_shot_clip(image_path, duration_sec, camera_movement, output_path):
    width, height, fps = config.VIDEO_WIDTH, config.VIDEO_HEIGHT, config.VIDEO_FPS
    total_frames = max(int(round(duration_sec * fps)), 1)
    z, x, y = _build_zoompan_expr(camera_movement, total_frames)
    sw, sh = width * 2, height * 2  # supersample before zoompan to reduce jitter

    vf = (
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase,"
        f"crop={sw}:{sh},"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={total_frames}:s={width}x{height}:fps={fps},"
        f"format=yuv420p"
    )
    run_ffmpeg(
        ["-loop", "1", "-i", image_path, "-vf", vf, "-t", str(duration_sec), "-r", str(fps), output_path],
        description=f"motion effect ({camera_movement}) on {os.path.basename(image_path)}",
    )
    return output_path


def run(project_name, skip_existing=True):
    paths = project_paths(project_name)
    shot_list = load_json(os.path.join(paths["shotlist"], "shot_list.json"))
    image_manifest = load_json(os.path.join(paths["images"], "image_manifest.json"))
    image_by_shot = {e["shot_id"]: os.path.join(paths["root"], e["image_file"]) for e in image_manifest["shots"]}

    clip_entries = []
    for shot in shot_list["shots"]:
        shot_id = shot["shot_id"]
        image_path = image_by_shot.get(shot_id)
        if not image_path or not os.path.exists(image_path):
            raise FileNotFoundError(f"No generated image found for {shot_id} — run stage7_images first.")

        clip_path = os.path.join(paths["clips"], f"{shot_id}.mp4")
        if skip_existing and os.path.exists(clip_path):
            print(f"  {shot_id}: cached, skipping")
        else:
            render_shot_clip(image_path, shot["duration_sec"], shot["camera_movement"], clip_path)
            print(f"  {shot_id}: rendered ({shot['camera_movement']}, {shot['duration_sec']}s)")

        clip_entries.append({
            "shot_id": shot_id,
            "segment_id": shot["segment_id"],
            "clip_file": os.path.relpath(clip_path, paths["root"]),
            "duration_sec": shot["duration_sec"],
        })

    manifest = {"clips": clip_entries}
    out_path = save_json(os.path.join(paths["clips"], "clip_manifest.json"), manifest)
    update_manifest(paths["root"], "motion", "complete", {"clip_count": len(clip_entries)})
    print(f"[stage8_motion] {len(clip_entries)} clips -> {out_path}")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    run(args.project, skip_existing=not args.force)
