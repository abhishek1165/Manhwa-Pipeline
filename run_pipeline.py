#!/usr/bin/env python3
"""
run_pipeline.py — runs the book-chapter-to-YouTube pipeline end to end (or
one stage at a time) for a single project.

EXAMPLES

  # Cheap planning pass — text/JSON only, nothing paid is generated.
  # Produces notes, script, shot list, and image prompts for review.
  python run_pipeline.py --input chapter1.pdf --project mybook_ch1 --mode plan

  # Review projects/mybook_ch1/05_shotlist/shot_list.csv and
  # projects/mybook_ch1/06_image_prompts/image_prompts.csv, edit by hand if
  # needed, then continue into paid rendering:
  python run_pipeline.py --project mybook_ch1 --mode full

  # After reviewing 07_images/ and 08_clips/, approve and render the final cut:
  python run_pipeline.py --project mybook_ch1 --approve
  python run_pipeline.py --project mybook_ch1 --mode full --from-stage assemble

  # Rerun just one stage (e.g. you hand-edited image_prompts.csv):
  python run_pipeline.py --project mybook_ch1 --only images --force

  # Quick unapproved look at the cut so far, without flipping the approval gate:
  python run_pipeline.py --project mybook_ch1 --only assemble --preview
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from utils.io_helpers import project_paths, set_approved, stage_is_complete

from stages import (
    stage1_extract, stage2_notes, stage3_script, stage4_narration,
    stage5_shotlist, stage6_image_prompts, stage7_images, stage8_motion,
    stage9_assemble, stage10_metadata,
)
import make_review_sheet

STAGE_RUNNERS = {
    "notes": lambda p, **kw: stage2_notes.run(p),
    "script": lambda p, **kw: stage3_script.run(p, kw.get("target_minutes")),
    "narration": lambda p, **kw: stage4_narration.run(p, skip_existing=not kw.get("force")),
    "shotlist": lambda p, **kw: stage5_shotlist.run(p),
    "image_prompts": lambda p, **kw: stage6_image_prompts.run(p),
    "images": lambda p, **kw: stage7_images.run(p, skip_existing=not kw.get("force")),
    "motion": lambda p, **kw: stage8_motion.run(p, skip_existing=not kw.get("force")),
    "assemble": lambda p, **kw: stage9_assemble.run(p, mode="preview" if kw.get("preview") else "final"),
    "metadata": lambda p, **kw: stage10_metadata.run(p),
}


def run_pipeline(project, source=None, mode="plan", only=None, from_stage=None,
                  force=False, preview=False, target_minutes=None):
    paths = project_paths(project)

    if source:
        stage1_extract.run(source, project)
    elif not stage_is_complete(paths["root"], "extract"):
        raise SystemExit(
            "No --input given and stage 'extract' hasn't run yet for this project. "
            "Pass --input <pdf_or_url> the first time you run a project."
        )

    stages_to_run = [only] if only else list(STAGE_RUNNERS.keys())

    if from_stage:
        idx = stages_to_run.index(from_stage)
        stages_to_run = stages_to_run[idx:]

    if mode == "plan" and not only:
        stages_to_run = [s for s in stages_to_run if s not in config.PLAN_MODE_SKIP_STAGES]

    for stage in stages_to_run:
        if not force and stage_is_complete(paths["root"], stage) and stage not in ("assemble",):
            print(f"[run_pipeline] {stage}: already complete, skipping (use --force to redo)")
            continue
        print(f"\n=== {stage} ===")
        STAGE_RUNNERS[stage](project, force=force, preview=preview, target_minutes=target_minutes)

    if mode == "plan" and not only:
        print(
            f"\n[run_pipeline] Plan mode complete. Nothing paid was generated. Review:\n"
            f"  {paths['shotlist']}/shot_list.csv\n"
            f"  {paths['image_prompts']}/image_prompts.csv\n"
            f"Then run with --mode full to render audio, images, and video."
        )

    if os.path.exists(os.path.join(paths["script"], "script.json")):
        review_path = make_review_sheet.generate(project)
        if review_path:
            print(f"[run_pipeline] Review sheet refreshed -> open {review_path} in a browser")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", required=True)
    parser.add_argument("--input", help="PDF path or URL — required the first time you run a project")
    parser.add_argument("--mode", choices=["plan", "full"], default=config.DEFAULT_MODE)
    parser.add_argument("--only", choices=list(STAGE_RUNNERS.keys()), help="Run a single stage")
    parser.add_argument("--from-stage", choices=list(STAGE_RUNNERS.keys()), help="Resume starting at this stage")
    parser.add_argument("--force", action="store_true", help="Rerun stages even if already complete/cached")
    parser.add_argument("--preview", action="store_true", help="For --only assemble: quick cut, skip approval gate")
    parser.add_argument("--approve", action="store_true", help="Mark this project approved for final render")
    parser.add_argument("--target-minutes", type=float, default=None, help="Rough target runtime for the script stage")
    args = parser.parse_args()

    if args.approve:
        paths = project_paths(args.project)
        set_approved(paths["root"], True)
        print(f"[run_pipeline] {args.project} marked APPROVED. Final render will now proceed.")
        if not args.only and not args.input:
            sys.exit(0)

    run_pipeline(
        args.project, source=args.input, mode=args.mode, only=args.only,
        from_stage=args.from_stage, force=args.force, preview=args.preview,
        target_minutes=args.target_minutes,
    )
