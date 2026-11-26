# Architecture

`storyboard.json` is the only shared input. Each stage reads it, reuses a cached output when the input hash still matches, and writes a line to `runs.jsonl` when it calls a provider. Secrets are redacted before they are written.

## One command

```powershell
python main.py
```

That validates the storyboard, rebuilds the radio cut from cached narration and the local music bed, and exports both MP4s. It does not spend API credit. New speech is a separate command: `python -m pipeline.narration --generate scene_02`.

## Stages

| Stage | Module | Cache | Status |
|---|---|---|---|
| Validate | `pipeline/validate.py` | n/a | Working. Schema plus duration, references, and unique seeds |
| Timeline | `pipeline/timeline.py` | n/a | Scene windows are the sum of that scene's shot durations. Narration starts 0.4 s after the cut |
| Narration | `pipeline/narration.py` | model + voice + exact Amharic text, per scene | Working. Plan by default. `human_review` stays `pending` until a person accepts the take |
| Music | `pipeline/music.py` | recipe + duration | Local sine-tone drone. Not an AI score |
| Assembly | `pipeline/assemble.py` | rebuilt each run (fast) | Ducking, loudness to about −16 LUFS, English SRT |
| Film | `pipeline/export_film.py` | rebuilt each run | Provisional 1920×1080 and 1080×1920 from licensed stills |
| Image provider | `pipeline/providers/image_provider.py` | n/a | FLUX.2 klein 4B on Cloudflare. Used by experiments, not by `python main.py` |
| Speech provider | `pipeline/providers/tts_provider.py` | n/a | Gemini TTS |
| Budget | `pipeline/budget.py`, `pipeline/costs.py` | n/a | Refuses an image call that would pass `DAILY_NEURON_LIMIT` |
| Run log | `pipeline/logging_config.py` | n/a | `runs.jsonl` |

Production keyframes and moving shots are not built. Empty placeholder modules for those stages were removed.

## Storyboard contract

Defined in `schema/storyboard.schema.json`.

- `project`: title, language `am`, subtitle language `en`, duration 63 seconds, both aspect ratios
- `scenes`: Amharic narration, English subtitle, Amharic visual description
- `shots`: duration, English image and motion prompts, seed, character references, `draft` or `approved`
- `end_card`: 3 seconds, on-screen title, AI disclosure

`pipeline/validate.py` checks what the schema cannot: shot durations plus the end card equal 63 seconds, every shot points at a real scene, every scene has a shot, character references exist, and seeds are unique.

## What regenerates when one thing changes

Narration is the stage with a per-scene cache.

- Change scene 2's Amharic text. The next narration plan marks scene 2 `would_generate` and the other five `reused`. Their WAV files are not rewritten.
- Change one shot's duration. The timeline, the radio cut, and both films are rebuilt, because those stages assemble the whole timeline. Narration WAVs stay cached if the spoken text did not change.
- A shot marked `draft` is not sent to a video model. There is no video model stage yet.

To show the cache on a recording:

```powershell
python -m pipeline narration
```

Edit one scene's `narration_am` in `storyboard.json`, run the same command again, and the plan prints `would_generate` for that scene only. Put the text back before `python main.py` if you do not intend to call Gemini.
