# Architecture

## Stages

Each stage is an independent script in `pipeline/`. Each reads `storyboard.json`, validates the inputs it needs, hashes them, reuses valid cached outputs, calls a provider only when needed, saves its output, and logs the call to `runs.jsonl`.

| Stage | Module | Status |
|---|---|---|
| Validate | `pipeline/validate.py` | Working, tested |
| Retry | `pipeline/retry.py` | Working, tested (backoff, transient vs permanent, quota) |
| Cache | `pipeline/cache.py` | Working, tested (input hash, sidecar `.meta.json`) |
| Run log | `pipeline/logging_config.py` | Working, tested (`runs.jsonl`, credential redaction) |
| Config | `pipeline/config.py` | Working, tested (`.env` plus environment variables, retry and timeout settings, daily neuron limit) |
| Cost estimate | `pipeline/costs.py` | Working, tested. Estimates from published per-tile rates; tiling rule is assumed |
| Daily budget | `pipeline/budget.py` | Working, tested. Refuses any call that would exceed `DAILY_NEURON_LIMIT` (UTC day, from `runs.jsonl`) |
| Keyframe provider | `pipeline/providers/image_provider.py` | Implemented, tested with mocked HTTP. Not yet run live |
| Keyframe experiment | `pipeline/experiment_keyframe.py` | Implemented, tested with a fake client. Capped at 4 sent calls per run (retries count). Not yet run live |
| Script | `pipeline/script.py` | Placeholder |
| Keyframes | `pipeline/keyframes.py` | Placeholder |
| Moving shots | `pipeline/shots.py` | Placeholder |
| Music | `pipeline/music.py` | Placeholder |
| Narration | `pipeline/narration.py` | Placeholder |
| Assembly | `pipeline/assemble.py` | Placeholder |

## Storyboard contract

`storyboard.json` is the only shared input. Its structure is defined in `schema/storyboard.schema.json`:

- `project`: title, language (`am`), subtitle language (`en`), duration, aspect ratios
- `style`: visual style and character references
- `music`: instrumental brief
- `scenes`: Amharic narration, English subtitle, Amharic visual description (original text, never auto-edited)
- `shots`: 8 to 12 shots, each with duration, English image and motion prompts, seed, character references, and a review status (`draft` or `approved`)
- `end_card`: duration (3 to 4 s), on-screen text, AI disclosure

Schema validation checks shape and ranges. `pipeline/validate.py` checks what the schema cannot express cleanly: durations, references, and seed uniqueness.

## Language handling

- Narration and visual descriptions: Amharic, UTF-8, unchanged unless you approve an edit.
- Image and video prompts: English, for model compatibility.
- Subtitles: English, derived from the Amharic narration and timed against the measured audio (not yet implemented).

## Caching and invalidation (planned)

Each output's cache key is a hash of only the inputs that affect it:

- Keyframe for shot N: its image prompt, its character references and their approved images, the style block, and its seed.
- Moving shot N: its keyframe hash, its motion prompt, its duration, and its seed.
- Narration for scene N: its Amharic narration text and the voice settings.
- Music: the music brief and the chosen candidate.
- Final export: all shot clips, narration files, music, subtitles, and the end card.

Changing one shot's image prompt regenerates that keyframe, its shot clip, and the final export. Changing one scene's narration regenerates that narration and the final export, and nothing else.

## Failure handling (planned)

- Transient errors: retry with exponential backoff, up to `MAX_RETRIES`.
- Timeouts: per-request timeout from `REQUEST_TIMEOUT_SECONDS`.
- Rate limits: respect the provider's retry-after value.
- Quota exhaustion: stop the stage, log it clearly, and offer the fallback provider or the still-image fallback. Do not retry indefinitely.
- Permanent errors (invalid request, content refusal): fail immediately with the message recorded in `runs.jsonl`.

## Review gate

Shots start as `draft`. Only shots marked `approved` should be sent to the video stage. This keeps unapproved keyframes from becoming expensive video jobs.
