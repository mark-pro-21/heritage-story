# The Sacrifice of Hashenge

A 63-second historical short about Cristóvão da Gama’s 1541–1543 campaign in the Ethiopian Highlands, told with Empress Sabla Wangel and Emperor Gelawdewos against Imam Ahmad. Narration is Amharic. Subtitles are English. The same storyboard produces a 16:9 film and a 9:16 film.

`storyboard.json` is the only shared input. The pipeline reads it, checks it, and builds audio and picture from it. Amharic narration is not rewritten by the tools.

## What you can watch

These files are a **provisional** cut: licensed stills with slow camera moves, the Amharic radio track, and English subtitles burned into the picture. They are not the finished film. Character keyframes are not approved, the music is a placeholder tone, and all 12 shots are still `draft`.

| What | Path |
|---|---|
| Radio cut (narration, placeholder music, subtitles) | `outputs/radio_cut/radio_cut.mp3` |
| 16:9 film | `outputs/film/heritage_short_16x9.mp4` |
| 9:16 film | `outputs/film/heritage_short_9x16.mp4` |

## The story

Six scenes, twelve shots (60 seconds) and a 3-second end card. The end card includes: “This film was created with AI-assisted tools.”

| Scene | English title |
|---|---|
| 1 | Family legacy |
| 2 | To the mountains of northern Ethiopia |
| 3 | Camp at Lake Hashenge |
| 4 | Battle of Ofla |
| 5 | Sacrifice |
| 6 | The fruit of sacrifice |

On-screen people are artistic reconstructions. No verified likeness was found for them. Costume and claim checks live in the research notes listed at the end.

## Setup

You need Python 3.11 or newer and FFmpeg (`winget install Gyan.FFmpeg` on Windows). The pipeline also looks for FFmpeg in the WinGet links folder, or in the `FFMPEG` environment variable.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
```

Put keys only in `.env`. That file is git-ignored. Real environment variables override it.

| Variable | Used for |
|---|---|
| `GEMINI_API_KEY` | Amharic narration (Gemini TTS, voice Charon) |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Keyframe experiments (FLUX.2 klein 4B). Not required for the radio cut or the provisional film |
| `DAILY_NEURON_LIMIT` | Daily cap for image calls. Default `10000` |
| `MAX_RETRIES`, `REQUEST_TIMEOUT_SECONDS` | Provider calls |

Check what is set, without printing secrets:

```powershell
python -m pipeline.config
```

## Commands

Rebuild both films from the storyboard and the cached narration. This does not call an API:

```powershell
python main.py
```

The same steps, separately:

```powershell
python -m pipeline validate
python -m pipeline narration
python -m pipeline radio-cut
python -m pipeline.export_film
```

`validate` checks `storyboard.json` against `schema/storyboard.schema.json`, then checks the rules the schema cannot express: durations add up to 63 seconds, every shot belongs to a scene, character references exist, and seeds are unique.

`narration` only prints a plan. It does not call the API. Generate a scene only when you mean to spend credit:

```powershell
python -m pipeline.narration --generate scene_02
```

Each scene is cached by model, voice, and the exact Amharic text. A change to one scene regenerates that scene only. New audio is marked `human_review=pending` until a person accepts it.

`radio-cut` mixes the cached narration over placeholder music, ducks the music under the voice, loudness-normalises the mix (about −16 LUFS, true peak near −1.5 dBTP), and writes English subtitles timed to the measured audio. It never calls an API. The report is `preview` until every scene has narration and that narration is approved.

`export_film` builds both aspect ratios from the stills already in the repo and the radio-cut audio. Run `radio-cut` first.

Tests:

```powershell
python -m pytest
```

## How a run is put together

| Step | Module | What it does |
|---|---|---|
| Validate | `pipeline/validate.py` | Schema and cross-field rules |
| Timeline | `pipeline/timeline.py` | Scene times from shot durations. Narration starts 0.4 s after each scene cut |
| Narration | `pipeline/narration.py` | One WAV per scene |
| Music | `pipeline/music.py` | Local sine-tone bed. Not a score |
| Assembly | `pipeline/assemble.py` | Radio cut, loudness, SRT |
| Film export | `pipeline/export_film.py` | Provisional 16:9 and 9:16 MP4s |
| Providers | `pipeline/providers/` | Gemini TTS and the Cloudflare image client |
| Run log | `pipeline/logging_config.py` | Appends `runs.jsonl`. Credentials are redacted |

Image experiments (`experiment_keyframe`, `experiment_shot8`, `experiment_ethiopia`) and the local composite tools (`composite_prototype`, `shoreline`, `land_mask`, `lighting`) are separate from the film export. They do not approve a shot. Production keyframes and moving shots are not built yet. Shots stay `draft` until a person marks them `approved`.

## Licences and labelling

- The Lake Hashenge landscape is Wikimedia Commons file `Lake_Hashenge.jpg`, uploaded by Melakuweb on 29 October 2018 as their own work, under **CC BY-SA 3.0**. Credit Melakuweb, link the licence, say the image was modified, and share derivatives under CC BY-SA 3.0 or a compatible licence. The source note is `outputs/prototype/sources/LANDSCAPE_SOURCE.md`.
- Narration uses the built-in Gemini voice Charon. No person’s voice is cloned. Only the public narration text is sent.
- Placeholder music is synthesised locally. It is not a licensed score.
- Do not put a photograph of a living person, or an AI portrait treated as a real likeness, in `references/` without recording who is depicted, the source, the licence, and permission.

The written report for the assignment is [REPORT.md](REPORT.md).

## Research notes

- [HISTORY_CHECKS.md](HISTORY_CHECKS.md) — which narration claims are verified, partial, unverified, or disputed
- [CHARACTER_VISUAL_SPECIFICATION.md](CHARACTER_VISUAL_SPECIFICATION.md) — what is documented about each figure, and what is interpretation
- [COSTUME_REFERENCES.md](COSTUME_REFERENCES.md) — clothing and armour evidence

## Still open before a finished film

- Native review of all six Amharic scenes
- An original score, and sound effects with recorded licences
- Approved character references and keyframes
- Animated shots that replace the stills
