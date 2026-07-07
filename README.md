# Book Chapter → YouTube Pipeline

Turns a book chapter (PDF or URL) into a reviewable, edit-ready YouTube video:
structured notes → narration script → narration audio → shot list → image
prompts → images → Ken Burns motion → assembled draft video → title/description/
hashtags — with a hard gate before the final render so nothing goes out without
a human looking at it first.

Every stage reads and writes plain JSON (some also get a CSV twin), so you can
open any intermediate step in a text editor or spreadsheet, edit it by hand,
and re-run just that stage.

## 1. Setup

```bash
pip install -r requirements.txt --break-system-packages   # or use a venv
cp .env.example .env                                       # then fill in your keys
```

You also need the `ffmpeg` binary on PATH (not a pip package):

```bash
# macOS
brew install ffmpeg
# Ubuntu/Debian
sudo apt install ffmpeg
# Windows: https://ffmpeg.org/download.html — add the bin folder to PATH
ffmpeg -version   # confirm it's on PATH
```

**API keys you'll need:**
- **Google Gemini** (`GEMINI_API_KEY`) — covers everything: notes, script, shot list, image prompts, metadata, OCR fallback (Gemini vision), **and** image generation (Imagen 3). Get one at [aistudio.google.com](https://aistudio.google.com).
- **ElevenLabs** (`ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`) — narration audio. Pick a `voice_id` from your ElevenLabs voice library.

## 2. Run it

```bash
# Cheap planning pass — text/JSON only. Nothing paid is generated yet.
python run_pipeline.py --input chapter1.pdf --project mybook_ch1 --mode plan
```

This produces notes → script → shot list → image prompts, timed against an
*estimated* reading pace (not real audio yet). Open these and read through them:

- `projects/mybook_ch1/05_shotlist/shot_list.csv`
- `projects/mybook_ch1/06_image_prompts/image_prompts.csv`

Edit the CSVs by hand if something's off (they're the source of truth if you
edit them — just also update the matching `.json`, since stages read the JSON).

```bash
# Happy with the plan? Continue into paid rendering (TTS + images + video).
python run_pipeline.py --project mybook_ch1 --mode full
```

Full mode re-runs the shot list against *real* narration durations once audio
exists, generates images, applies motion, and stops before the final render:

```
[stage9_assemble] BLOCKED: this project is not yet approved.
  Review 07_images/, 08_clips/, and the narration audio in 04_narration/audio/.
  If it looks good, run: python run_pipeline.py --project mybook_ch1 --approve
```

```bash
# Look at a quick unapproved cut any time:
python run_pipeline.py --project mybook_ch1 --only assemble --preview

# When it's actually ready:
python run_pipeline.py --project mybook_ch1 --approve
python run_pipeline.py --project mybook_ch1 --mode full --from-stage assemble
```

Whole book, one chapter per PDF in a folder:
```bash
python batch_run.py --input-dir ./chapters --mode plan
```

## 3. Folder structure

```
projects/<name>/
  00_source/            drop background_music.mp3 here if you want it mixed in
  01_raw_text/          raw_text.json
  02_notes/             chapter_notes.json
  03_script/            script.json
  04_narration/         narration_manifest.json, audio/<segment_id>.mp3
  05_shotlist/          shot_list.json + .csv
  06_image_prompts/     image_prompts.json + .csv
  07_images/            <shot_id>.png, thumbnails/, image_manifest.json
  08_clips/              <shot_id>.mp4 (silent), clip_manifest.json
  09_final/             final_video.mp4, preview.mp4, edit_manifest.json
  10_metadata/          metadata.json (titles/description/hashtags/chapters)
  review.html           open this in a browser — every shot's image, narration,
                         and camera movement in one scroll (see §4)
  manifest.json         per-stage status + the approval flag
```

`examples/` has a small hand-written sample chapter and the JSON/CSV each
stage would produce from it, so you can see the data shape without spending
any API credits.

## 4. The review sheet

`run_pipeline.py` regenerates `projects/<name>/review.html` at the end of
every run (as soon as a script exists) — a static, self-contained page, no
server, no build step. Open it directly in a browser. Every shot shows its
generated image (or a plain placeholder with the visual description, if you're
still in plan mode / haven't rendered images yet), camera movement, duration,
and narration; each segment gets its own audio player; click any shot to
expand its full description and image prompt.

It's read-only on purpose — it doesn't flip the approval flag itself, since a
static file with no backend shouldn't be the thing that authorizes a render.
Approval stays a deliberate CLI action:
```bash
python run_pipeline.py --project mybook_ch1 --approve
```
Regenerate it any time without rerunning the whole pipeline:
```bash
python make_review_sheet.py --project mybook_ch1
```

## 5. Why it's built this way (worth knowing before you rely on it)

- **Structured output, not parsed text.** The LLM stages force Claude to
  return data through a schema-constrained tool call (see `utils/llm_client.py`)
  instead of asking it to "please output JSON" — no markdown fences to strip,
  no occasional malformed output.
- **ffmpeg directly, not a Python video library.** `zoompan`/`xfade`/concat
  CLI syntax has been stable for years; Python video libraries have had
  breaking API changes across versions. Fewer moving parts to break later.
- **Real durations drive timing, not guesses.** The shot list times itself
  against actual TTS audio length once it exists, not a word-count estimate.
- **Everything is cached/idempotent.** Re-running a stage skips work that's
  already done (matching output file exists) unless you pass `--force` —
  important since TTS and image generation cost real money per call.
- **The approval gate is code, not a reminder.** `stage9_assemble` literally
  won't produce `final_video.mp4` until `manifest.json` has `"approved": true`.

## 6. Two things worth knowing before you publish

**Copyright.** If the source chapters aren't yours (or public domain, or
material you're licensed to adapt), turning them into narrated video sits in
a real gray zone — "I added AI" doesn't make it fair use; what matters is how
transformative the result is and how much of the original's expression
survives. Every content-generation prompt in this pipeline is instructed to
paraphrase and synthesize rather than reproduce (see `COPYRIGHT_SAFE_INSTRUCTIONS`
in `utils/llm_client.py`), but that's a floor, not a guarantee — it doesn't
make the underlying use of the material lawful on its own. This isn't legal
advice; if this is commercial or at scale, it's worth a real conversation with
someone who knows IP law in your jurisdiction.

**Platform policy.** YouTube's disclosure requirement targets content
realistic enough that a viewer could mistake it for real footage of a real
person, place, or event — the built-in "Altered or Synthetic Content" toggle
in YouTube Studio. Stylized/illustrated visuals (this pipeline's default —
see `STYLE_BIBLE` in `config.py`) and a non-cloned narration voice generally
fall outside that requirement, and AI-assisted scripts/titles/thumbnails are
explicitly exempted as "production assistance." The bigger current risk for
this kind of pipeline isn't the disclosure toggle — it's landing in YouTube's
ongoing enforcement against mass-produced, low-original-value AI content
(several large channels were terminated over exactly this in late 2025 and
into 2026). The review-before-publish step you already had in mind is the
real defense here: add genuine commentary/perspective, don't just publish
the raw pipeline output.

## 7. Extending it

- **Swap providers:** `utils/llm_client.py`, `utils/tts_client.py`, and
  `utils/image_client.py` are the only files that talk to external APIs —
  point them at a different provider without touching stage logic.
- **Smoother transitions:** stage9 uses hard cuts between shots (via ffmpeg's
  concat demuxer — simple and reliable). Crossfades via `xfade` are a
  reasonable v2 addition if you want that look.
- **Character consistency across images:** the shared style bible + reused
  character descriptors (stage6) help, but independently-generated images
  will never be as consistent as a real production pipeline with reference-
  image conditioning. If your image provider supports image-to-image or
  reference conditioning, stage7 is the place to wire that in.
- **The review sheet is read-only by design** (see §4) — a natural next step
  if you want more than viewing is a "flag this shot" checkbox that writes
  back to a small JSON file `make_review_sheet.py` also reads, so flagged
  shots surface at the top on the next regeneration.
