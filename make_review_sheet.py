#!/usr/bin/env python3
"""
make_review_sheet.py — generates review.html for one project: every shot's
image (or a plain placeholder if not rendered yet), its narration snippet
and camera movement, and one audio player per segment — all in one scroll,
so you can approve or send back a whole video without opening ten folders.

Pure Python string templating. No build step, no server, no external fonts
or CDN dependencies — it has to open correctly by double-clicking the file,
including offline, since it lives inside projects/<name>/ next to the media
it references via relative paths.

This page is READ-ONLY by design. It does not flip the approval flag —
that stays a deliberate CLI action:
  python run_pipeline.py --project <name> --approve
A static file with no backend shouldn't be the thing that authorizes a
render; keeping that split is the point of the review gate.

Usage:
  python make_review_sheet.py --project mybook_ch1
Regenerate any time — it just reads whatever exists so far.
"""
import argparse
import html as html_lib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.io_helpers import project_paths, load_json, load_manifest

CAMERA_ICONS = {
    "zoom_in": '<path d="M2 2H6M2 2V6M14 2H10M14 2V6M2 14H6M2 14V10M14 14H10M14 14V10" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round"/>',
    "zoom_out": '<path d="M5 3H1M1 3V7M11 3H15M15 3V7M5 13H1M1 13V9M11 13H15M15 13V9" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round"/>',
    "pan_left": '<path d="M13 8H3M3 8L7 4M3 8L7 12" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    "pan_right": '<path d="M3 8H13M13 8L9 4M13 8L9 12" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    "static": '<circle cx="8" cy="8" r="2.5" fill="currentColor"/>',
}
CAMERA_LABELS = {
    "zoom_in": "Zoom in", "zoom_out": "Zoom out",
    "pan_left": "Pan left", "pan_right": "Pan right", "static": "Static",
}


def _esc(text):
    return html_lib.escape(str(text or ""), quote=True)


def _try_load(path):
    return load_json(path) if os.path.exists(path) else None


def _icon(movement):
    body = CAMERA_ICONS.get(movement, CAMERA_ICONS["static"])
    return f'<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">{body}</svg>'


def _shot_card(shot, index, image_rel_path, prompt_text):
    movement = shot.get("camera_movement", "static")
    frame_no = f"{index:03d}"
    duration = f'{shot.get("duration_sec", 0):.1f}s'

    if image_rel_path:
        media = f'<img src="{_esc(image_rel_path)}" alt="" loading="lazy">'
        state_cls = ""
    else:
        media = f'<div class="placeholder-text">{_esc(shot.get("visual_description", ""))}</div>'
        state_cls = " is-pending"

    detail = _esc(shot.get("visual_description", ""))
    if prompt_text:
        detail += f'<br><br><span class="detail-label">Image prompt</span><br>{_esc(prompt_text)}'

    return f'''
<article class="frame{state_cls}" tabindex="0" onclick="this.classList.toggle('is-open')"
         onkeydown="if(event.key==='Enter')this.classList.toggle('is-open')">
  <div class="frame-media">{media}</div>
  <div class="frame-rail" aria-hidden="true"></div>
  <div class="frame-tab">{frame_no}</div>
  <div class="frame-meta">
    <span class="cam" title="{_esc(CAMERA_LABELS.get(movement, movement))}">{_icon(movement)}{_esc(CAMERA_LABELS.get(movement, movement))}</span>
    <span class="dur">{duration}</span>
  </div>
  <div class="frame-detail">
    <p class="snippet">&ldquo;{_esc(shot.get("narration_snippet", ""))}&rdquo;</p>
    <p class="desc">{detail}</p>
  </div>
</article>'''


def _segment_block(seg, shots, shot_start_index, image_by_shot, prompt_by_shot, audio_rel_path):
    if audio_rel_path:
        audio_html = f'<audio controls preload="none" src="{_esc(audio_rel_path)}"></audio>'
    else:
        audio_html = '<span class="no-audio">Narration audio not generated yet</span>'

    cards = "".join(
        _shot_card(shot, shot_start_index + i, image_by_shot.get(shot["shot_id"]), prompt_by_shot.get(shot["shot_id"]))
        for i, shot in enumerate(shots)
    )

    return f'''
<section class="segment">
  <div class="segment-head">
    <span class="segment-id">{_esc(seg["id"])}</span>
    <p class="segment-text">{_esc(seg.get("narration_text", ""))}</p>
    {audio_html}
  </div>
  <div class="frame-grid">{cards}</div>
</section>'''


def generate(project_name):
    paths = project_paths(project_name)
    root = paths["root"]

    script = _try_load(os.path.join(paths["script"], "script.json"))
    if not script:
        print(f"[make_review_sheet] No script.json yet for '{project_name}' — "
              f"run at least through the script stage first.")
        return None

    shot_list = _try_load(os.path.join(paths["shotlist"], "shot_list.json"))
    image_prompts = _try_load(os.path.join(paths["image_prompts"], "image_prompts.json"))
    image_manifest = _try_load(os.path.join(paths["images"], "image_manifest.json"))
    narration_manifest = _try_load(os.path.join(paths["narration"], "narration_manifest.json"))
    manifest = load_manifest(root)

    shots_by_segment = {}
    if shot_list:
        for shot in shot_list["shots"]:
            shots_by_segment.setdefault(shot["segment_id"], []).append(shot)

    image_by_shot = {}
    if image_manifest:
        for entry in image_manifest.get("shots", []):
            full = os.path.join(root, entry["image_file"])
            if os.path.exists(full):
                image_by_shot[entry["shot_id"]] = entry["image_file"]

    audio_by_segment = {}
    if narration_manifest:
        for entry in narration_manifest.get("segments", []):
            full = os.path.join(root, entry["audio_file"])
            if os.path.exists(full):
                audio_by_segment[entry["id"]] = entry["audio_file"]

    prompt_by_shot = {}
    if image_prompts:
        for sp in image_prompts.get("shot_prompts", []):
            prompt_by_shot[sp["shot_id"]] = sp.get("prompt", "")

    approved = manifest.get("approved", False)
    total_shots = sum(len(v) for v in shots_by_segment.values())
    rendered_images = len(image_by_shot)
    total_duration = sum(s.get("duration_sec", 0) for shots in shots_by_segment.values() for s in shots)

    segments_html = []
    running_index = 1
    for seg in script["segments"]:
        shots = shots_by_segment.get(seg["id"], [])
        segments_html.append(_segment_block(
            seg, shots, running_index, image_by_shot, prompt_by_shot, audio_by_segment.get(seg["id"]),
        ))
        running_index += len(shots)

    if not shots_by_segment:
        segments_html.append(
            '<p class="empty-note">No shot list yet — run the shotlist stage, then regenerate this page.</p>'
        )

    doc = _PAGE_TEMPLATE.format(
        title=_esc(script.get("working_title", project_name)),
        project=_esc(project_name),
        status_class="approved" if approved else "pending",
        status_text="Approved for final render" if approved else "Not yet approved",
        shot_count=total_shots,
        rendered_count=rendered_images,
        duration_min=f"{total_duration // 60:.0f}:{total_duration % 60:02.0f}",
        segments="".join(segments_html),
        project_name_for_cli=_esc(project_name),
    )

    out_path = os.path.join(root, "review.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"[make_review_sheet] {total_shots} shots, {rendered_images} rendered -> {out_path}")
    return out_path


_PAGE_TEMPLATE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review — {title}</title>
<style>
  :root {{
    --bg: #18161a; --surface: #221f24; --surface-raised: #2a262c;
    --border: #3a353d; --text: #edeae4; --text-2: #a39e9c; --text-3: #726d6b;
    --amber: #e0a458; --green: #7cb88a; --coral: #c1584f;
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --font-mono: ui-monospace, "SF Mono", "Cascadia Code", "Roboto Mono", Consolas, monospace;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--bg); color: var(--text);
    font-family: var(--font-sans); line-height: 1.5; padding: 32px 20px 80px;
  }}
  a {{ color: var(--amber); }}
  .wrap {{ max-width: 980px; margin: 0 auto; }}
  header.top {{
    display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px 18px;
    border-bottom: 1px solid var(--border); padding-bottom: 20px; margin-bottom: 28px;
  }}
  .eyebrow {{
    font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--text-3);
  }}
  h1 {{ font-size: 22px; font-weight: 600; margin: 4px 0 0; flex-basis: 100%; }}
  .stats {{ font-family: var(--font-mono); font-size: 12px; color: var(--text-2); display: flex; gap: 16px; }}
  .status-pill {{
    font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.04em;
    padding: 4px 10px; border-radius: 3px; border: 1px solid; margin-left: auto;
  }}
  .status-pill.approved {{ color: var(--green); border-color: var(--green); background: rgba(124,184,138,0.08); }}
  .status-pill.pending {{ color: var(--amber); border-color: var(--amber); background: rgba(224,164,88,0.08); }}

  .segment {{ margin-bottom: 40px; }}
  .segment-head {{ margin-bottom: 16px; }}
  .segment-id {{
    font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--amber);
  }}
  .segment-text {{ font-size: 16px; color: var(--text); margin: 6px 0 10px; max-width: 68ch; }}
  audio {{ height: 32px; width: 100%; max-width: 420px; }}
  .no-audio {{ font-family: var(--font-mono); font-size: 12px; color: var(--text-3); }}

  .frame-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 14px;
  }}
  .frame {{
    position: relative; background: var(--surface-raised); border: 1px solid var(--border);
    border-radius: 6px; padding-left: 10px; cursor: pointer; overflow: hidden;
  }}
  .frame:focus-visible {{ outline: 2px solid var(--amber); outline-offset: 2px; }}
  .frame-rail {{
    position: absolute; left: 0; top: 0; bottom: 0; width: 10px;
    background-image: radial-gradient(circle, var(--bg) 2px, transparent 2.5px);
    background-size: 100% 16px; background-position: center;
  }}
  .frame-media {{
    aspect-ratio: 16/9; background: var(--surface); display: flex;
    align-items: center; justify-content: center; overflow: hidden;
  }}
  .frame-media img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .placeholder-text {{
    font-size: 11px; color: var(--text-3); padding: 12px; text-align: center;
    border: 1px dashed var(--border); margin: 8px; border-radius: 4px; line-height: 1.4;
  }}
  .frame.is-pending .frame-tab {{ color: var(--coral); }}
  .frame-tab {{
    position: absolute; top: 6px; left: 16px; font-family: var(--font-mono);
    font-size: 11px; color: var(--text-2); background: rgba(0,0,0,0.55);
    padding: 1px 5px; border-radius: 3px;
  }}
  .frame-meta {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 8px 10px; font-family: var(--font-mono); font-size: 11px; color: var(--text-2);
  }}
  .cam {{ display: flex; align-items: center; gap: 5px; }}
  .frame-detail {{
    max-height: 0; overflow: hidden; transition: max-height 0.25s ease;
    padding: 0 10px; font-size: 13px; color: var(--text-2);
  }}
  .frame.is-open .frame-detail {{ max-height: 400px; padding-bottom: 12px; }}
  .snippet {{ font-style: italic; color: var(--text); margin: 0 0 6px; }}
  .desc {{ margin: 0; }}
  .detail-label {{
    font-family: var(--font-mono); font-size: 10px; text-transform: uppercase;
    letter-spacing: 0.06em; color: var(--text-3);
  }}
  .empty-note {{ color: var(--text-2); font-size: 14px; }}

  footer {{
    margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border);
    font-size: 13px; color: var(--text-2);
  }}
  footer code {{
    font-family: var(--font-mono); background: var(--surface); padding: 2px 6px;
    border-radius: 3px; color: var(--text);
  }}
  @media (prefers-reduced-motion: reduce) {{ .frame-detail {{ transition: none; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="eyebrow">Review sheet &middot; {project}</div>
    <h1>{title}</h1>
    <div class="stats">
      <span>{shot_count} shots</span>
      <span>{rendered_count}/{shot_count} rendered</span>
      <span>~{duration_min} min</span>
    </div>
    <span class="status-pill {status_class}">{status_text}</span>
  </header>

  {segments}

  <footer>
    This page is read-only and regenerated by <code>make_review_sheet.py</code> — it doesn't
    approve anything itself. Click any frame to see its full description and image prompt.
    When everything here looks right:<br>
    <code>python run_pipeline.py --project {project_name_for_cli} --approve</code>
  </footer>
</div>
</body>
</html>'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    generate(args.project)
