"""
Stage 9 — Assemble
Input:  projects/<name>/08_clips/clip_manifest.json (silent shot clips)
        projects/<name>/04_narration/narration_manifest.json (per-segment audio)
Output: projects/<name>/09_final/final_video.mp4  (requires --approve, see below)
        projects/<name>/09_final/preview.mp4      (quick draft, no approval needed)
        projects/<name>/09_final/edit_manifest.json (timeline reference for a real NLE)

THE REVIEW GATE: this is where "review and edit before publishing" is
enforced in code, not just intention. final_video.mp4 will not render until
the project manifest has "approved": true (see run_pipeline.py --approve).
Use --preview any time to generate a fast, unapproved cut to review against.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.io_helpers import project_paths, load_json, save_json, update_manifest, is_approved
from utils.media_helpers import run_ffmpeg, get_duration_seconds


def _concat_files(file_paths, output_path, description):
    list_path = output_path + ".concat_list.txt"
    with open(list_path, "w") as f:
        for p in file_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", output_path], description)
    os.remove(list_path)


def _build_segment_clip(shot_clips, audio_path, output_path, tmp_dir):
    silent_path = os.path.join(tmp_dir, os.path.basename(output_path) + ".silent.mp4")
    _concat_files(shot_clips, silent_path, "concatenate shots within segment")
    run_ffmpeg(
        ["-i", silent_path, "-i", audio_path, "-c:v", "copy", "-c:a", "aac",
         "-map", "0:v:0", "-map", "1:a:0", "-shortest", output_path],
        description="mux segment audio",
    )
    return output_path


def _apply_background_music(video_path, music_path, output_path, music_volume=0.12):
    run_ffmpeg(
        ["-i", video_path, "-i", music_path,
         "-filter_complex",
         f"[1:a]volume={music_volume},aloop=loop=-1:size=2e9[bg];"
         f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
         "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-shortest", output_path],
        description="mix background music",
    )
    return output_path


def run(project_name, mode="final"):
    paths = project_paths(project_name)
    root = paths["root"]

    if mode == "final" and config.REQUIRE_APPROVAL_FOR_ASSEMBLY and not is_approved(root):
        print(
            "[stage9_assemble] BLOCKED: this project is not yet approved.\n"
            "  Review 07_images/, 08_clips/, and the narration audio in 04_narration/audio/.\n"
            "  If it looks good, run: python run_pipeline.py --project "
            f"{project_name} --approve\n"
            "  Or generate a quick unapproved look with: --mode preview"
        )
        return None

    clip_manifest = load_json(os.path.join(paths["clips"], "clip_manifest.json"))
    narration_manifest = load_json(os.path.join(paths["narration"], "narration_manifest.json"))
    audio_by_seg = {s["id"]: os.path.join(root, s["audio_file"]) for s in narration_manifest["segments"]}

    clips_by_segment = {}
    for clip in clip_manifest["clips"]:
        clips_by_segment.setdefault(clip["segment_id"], []).append(clip)

    tmp_dir = os.path.join(paths["final"], "_tmp")
    os.makedirs(tmp_dir, exist_ok=True)

    segment_clips, timeline, cursor = [], [], 0.0
    for seg_id, clips in clips_by_segment.items():
        clip_paths = [os.path.join(root, c["clip_file"]) for c in clips]
        seg_output = os.path.join(tmp_dir, f"{seg_id}_with_audio.mp4")
        _build_segment_clip(clip_paths, audio_by_seg[seg_id], seg_output, tmp_dir)
        duration = get_duration_seconds(seg_output)
        timeline.append({
            "segment_id": seg_id, "start_sec": round(cursor, 2), "end_sec": round(cursor + duration, 2),
            "shots": [c["shot_id"] for c in clips],
        })
        cursor += duration
        segment_clips.append(seg_output)

    output_name = "final_video.mp4" if mode == "final" else "preview.mp4"
    output_path = os.path.join(paths["final"], output_name)
    _concat_files(segment_clips, output_path, "concatenate segments")

    music_path = os.path.join(paths["source"], "background_music.mp3")
    if os.path.exists(music_path):
        with_music_path = output_path.replace(".mp4", "_with_music.mp4")
        _apply_background_music(output_path, music_path, with_music_path)
        os.replace(with_music_path, output_path)
        print("  background_music.mp3 found in 00_source/ — mixed in at low volume")

    edit_manifest = {"total_duration_sec": round(cursor, 2), "segments": timeline}
    save_json(os.path.join(paths["final"], "edit_manifest.json"), edit_manifest)

    if mode == "final":
        update_manifest(root, "assemble", "complete", {"duration_sec": edit_manifest["total_duration_sec"]})
    print(f"[stage9_assemble] {mode} -> {output_path} ({edit_manifest['total_duration_sec']}s)")
    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--mode", choices=["final", "preview"], default="final")
    args = parser.parse_args()
    run(args.project, args.mode)
