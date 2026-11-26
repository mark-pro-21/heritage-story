# The Sacrifice of Hashenge: AI heritage short

A reproducible AI pipeline that turns `storyboard.json` into a 90-second Amharic-narrated historical short, with English subtitles, exported in 9:16 and 16:9.

**Status: milestone 2–3 (foundation and engineering core).** Working and tested: the storyboard contract (JSON Schema plus cross-field validation), retry with backoff, input-hash caching, and the `runs.jsonl` logger with secret redaction. The production stages (keyframes, shots, music, narration, assembly) are still placeholders, and no paid provider has been connected. The one-command film run does not exist yet, so this README does not claim it does. Historical checks are in [HISTORY_CHECKS.md](HISTORY_CHECKS.md).

## Prerequisites

- Python 3.11 or newer (developed on 3.14)
- git
- FFmpeg (needed from milestone 4; not yet required for validation)

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Environment configuration

```powershell
copy .env.example .env
```

Fill in `.env` with your own keys. `.env` is git-ignored. Never commit it.

## Validate the storyboard

```powershell
python -m pipeline.validate storyboard.json
python -m pytest
```

The validator checks the JSON Schema, then the cross-field rules: shot durations plus the end card equal the film duration, every shot points at a real scene, and character references exist.

## Run the pipeline

Not yet available. Planned command, from milestone 4 onward:

```powershell
python -m pipeline film
```

## Expected outputs

Planned, in `outputs/`: keyframes, shot clips, narration audio per scene, the chosen music track, and `outputs/final/` with the 9:16 and 16:9 MP4s. Nothing has been generated yet.

## Cost considerations

Measured costs are recorded in [COSTS.md](COSTS.md). Nothing has been measured yet.

## Troubleshooting

Failures and their fixes are recorded in [FAILURES.md](FAILURES.md).

## Documents

- [DESIGN.md](DESIGN.md): audience, intent, and user tests
- [ARCHITECTURE.md](ARCHITECTURE.md): stages, contracts, caching, failure handling
- [EXPERIMENTS.md](EXPERIMENTS.md): hypothesis, change, result
- [FAILURES.md](FAILURES.md): what broke and how it was handled
- [COSTS.md](COSTS.md): measured latency, GPU minutes, cost
- [ETHICS.md](ETHICS.md): consent, licences, AI labelling
