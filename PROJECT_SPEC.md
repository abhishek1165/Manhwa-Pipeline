# Project Spec: Book Chapter → YouTube Video Pipeline

This is the brief for this project — written so it can be handed to a coding
agent (Claude Code or similar) to extend, rebuild, or port a piece of this
system with full context, not just the current code.

## Goal

Given one book chapter (PDF file or URL), produce everything needed for a
YouTube video ABOUT that chapter — structured notes, a narration script,
narration audio, a timed shot list, AI image prompts and images, a motion-
edited draft video, and title/description/hashtag metadata — as a set of
plain JSON/CSV files plus rendered media, organized in one folder per
project. A human reviews and edits before anything is published; the
pipeline assists that human, it does not replace their judgment.

## Non-goals

- Not a fully-automated publish-to-YouTube pipeline. There is no YouTube
  upload step by design — output is a local draft for a human to review, cut,
  and upload themselves.
- Not attempting perfect character consistency across independently
  generated images (a hard problem without reference-image conditioning).
  A shared style bible + reused descriptors is the ceiling for this version.
- Not a general video editor. Stage 9 produces one straightforward cut
  (ordered shots, hard cuts, one audio track, optional background music) —
  not multi-track editing, not automatic music-beat-syncing, not captions.

## Architecture

Ten stages, each a pure function of the previous stage's output file(s),
run either as one pipeline (`run_pipeline.py`) or individually:

| # | Stage | Reads | Writes | Cost |
|---|-------|-------|--------|------|
| 1 | extract | PDF or URL | `01_raw_text/raw_text.json` | free |
| 2 | notes | raw_text.json | `02_notes/chapter_notes.json` | LLM tokens |
| 3 | script | chapter_notes.json | `03_script/script.json` | LLM tokens |
| 4 | narration | script.json | `04_narration/audio/*.mp3` + manifest | **paid (TTS, per char)** |
| 5 | shotlist | script.json + narration manifest (or estimate) | `05_shotlist/shot_list.{json,csv}` | LLM tokens |
| 6 | image_prompts | shot_list.json + chapter_notes.json | `06_image_prompts/image_prompts.{json,csv}` | LLM tokens |
| 7 | images | image_prompts.json | `07_images/*.png` + manifest | **paid (per image)** |
| 8 | motion | images + shot_list (durations, camera_movement) | `08_clips/*.mp4` (silent) | free (ffmpeg) |
| 9 | assemble | clips + narration audio | `09_final/final_video.mp4` + edit_manifest.json | free (ffmpeg); **gated on human approval** |
| 10 | metadata | chapter_notes + script + narration manifest | `10_metadata/metadata.json` | LLM tokens |

**Two run modes**, controlled by `config.PLAN_MODE_SKIP_STAGES`:
- `plan`: stages 1-3, 5-6 only. Shot timing uses a deterministic word-count
  estimate (2.5 words/sec) since no real audio exists yet. Nothing paid runs.
  This mirrors "review the plan before spending money" as a first-class mode,
  not an afterthought.
- `full`: all ten stages. Stage 5 automatically re-times itself against real
  narration duration once stage 4 has produced audio (checks for
  `narration_manifest.json`; falls back to the estimate if absent).

**The approval gate** (stage 9): `manifest.json` at the project root has an
`approved: bool` field. `stage9_assemble.run(mode="final")` refuses to write
`final_video.mp4` unless that flag is true. `--preview` mode bypasses the
gate to produce a quick unapproved look. This is the literal implementation
of "review and edit before publishing" — a code constraint, not a policy note.

**The review sheet** (`make_review_sheet.py`, not one of the ten numbered
stages): a static, self-contained HTML file regenerated at the end of every
`run_pipeline.py` run once a script exists. Reads whatever data currently
exists (shot list, image manifest, narration manifest — all optional) and
renders every shot's image-or-placeholder, camera movement, duration, and
narration, with one audio player per segment. Deliberately read-only — it
has no backend, so it cannot itself flip `approved`; that stays a CLI action.
This is the only user-facing frontend in the project; everything else is a
CLI + files.

## Data contracts

Every LLM-produced JSON file is schema-constrained via Claude tool-use
(force a specific tool whose `input_schema` is the target shape — see
`utils/llm_client.call_llm_json`), not parsed from free-text output. The
schemas live in `schemas/*.schema.json` (JSON Schema draft 2020-12) and are
the actual contract between stages — a stage should never need to guess the
shape of its input.

Shot lists and image prompts also get a flattened CSV twin
(`utils.io_helpers.save_csv`/`load_csv`) specifically so they can be reviewed
and hand-edited in a spreadsheet. If you add a new stage that a human should
review before continuing, give it a CSV twin too.

## Conventions a coding agent should follow when extending this

1. **One folder per project**, numbered subfolders in pipeline order
   (`utils.io_helpers.project_paths` is the single source of truth for paths
   — never construct a project path inline in a stage file).
2. **Idempotent by default.** Any stage that calls a paid API must check
   whether its output already exists and skip regenerating it unless
   `--force` is passed (see `stage4_narration.py` / `stage7_images.py` for
   the pattern). Money-spending code that isn't idempotent is a bug.
3. **Manifest every stage.** Call `utils.io_helpers.update_manifest(project_root,
   stage_name, "complete", {...any useful stats...})` at the end of every
   stage's `run()`. This is what makes resumability and `--force` possible.
4. **New external API → new file in `utils/`.** Stage files should never call
   `requests`/an SDK directly; that indirection is what makes swapping
   providers a one-file change (see README §6).
5. **Cost-aware.** Any new paid stage should print a rough pre-flight
   estimate (see `utils/cost_tracker.py`) before spending money, and that
   estimate should be based on the actual unit the provider bills on
   (characters, images, tokens — not a flat guess).
6. **Copyright-conscious prompting.** Any new stage whose system prompt
   touches the source chapter text should include
   `utils.llm_client.COPYRIGHT_SAFE_INSTRUCTIONS` (paraphrase, don't
   reproduce, cap direct quotes) — this is a floor to build on, not a
   substitute for the human review step.
7. **ffmpeg over Python video libraries**, for the reasons in README §4 —
   don't reach for moviepy/similar without a specific reason CLI ffmpeg can't
   satisfy.
8. **Every stage is runnable alone.** Each `stages/stageN_*.py` has its own
   `argparse` CLI (`python stages/stageN_x.py --project name`) in addition to
   being called from `run_pipeline.py` — useful when you've hand-edited one
   stage's output and only need to rerun what comes after it.

## Acceptance criteria for a "done" stage

- [ ] Has a schema in `schemas/` if its output is LLM-structured data
- [ ] Writes to the correct subfolder via `project_paths()`, never a hardcoded path
- [ ] Calls `update_manifest()` on success
- [ ] Skips already-complete work unless `--force` (if it's a paid stage)
- [ ] Has its own CLI entry point (`argparse` + `if __name__ == "__main__"`)
- [ ] Prints a one-line human-readable summary of what it did and where it wrote output
- [ ] Registered in `run_pipeline.STAGE_RUNNERS` and, if free/cheap, absent
      from `config.PLAN_MODE_SKIP_STAGES`
