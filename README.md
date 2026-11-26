# The Sacrifice of Hashenge: AI heritage short

A reproducible AI pipeline that turns `storyboard.json` into a 90-second Amharic-narrated historical short, with English subtitles, exported in 9:16 and 16:9.

**Status: milestone 2–3 (foundation and engineering core).** Working and tested: the storyboard contract (JSON Schema plus cross-field validation), retry with backoff, input-hash caching, and the `runs.jsonl` logger with secret redaction. The keyframe provider (FLUX.2 klein 4B on Cloudflare Workers AI) and its controlled experiment are implemented and tested with mocked HTTP. **No live call has been made yet**, because credentials have not been added. The other production stages (shots, music, narration, assembly) are still placeholders. The one-command film run does not exist yet, so this README does not claim it does. Historical checks are in [HISTORY_CHECKS.md](HISTORY_CHECKS.md).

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

### Adding the Cloudflare credentials (local only)

You never need to paste a token into chat. Add it on your own machine:

1. Find your **account ID** in the Cloudflare dashboard (the Workers AI page or the account home page).
2. Create an **API token** at <https://dash.cloudflare.com/profile/api-tokens>. If you build a custom token, give it the two Workers AI permissions named **Workers AI - Read** and **Workers AI - Edit**, and nothing else. Copy the token once, when it is shown. Cloudflare will not show it again.
3. In the project folder, copy the template and edit it in a text editor:
   ```powershell
   copy .env.example .env
   notepad .env
   ```
4. Set the two lines:
   ```
   CLOUDFLARE_ACCOUNT_ID=your-account-id
   CLOUDFLARE_API_TOKEN=your-token
   ```
5. Save the file. `.env` is listed in `.gitignore`. Check with `git check-ignore -v .env`, which should print a match.
6. Check the setup without showing the token:
   ```powershell
   python -m pipeline.config
   ```
   It should print `Cloudflare account ID: set` and `Cloudflare API token:  set`. It exits with status 0 when both are set, and 1 otherwise.

Real environment variables override `.env`, so you can also set them per session with `$env:CLOUDFLARE_API_TOKEN = "..."` in PowerShell. The token is never printed, logged, or written to `runs.jsonl`.

### Cost control

`DAILY_NEURON_LIMIT` (default `10000`, the free daily allocation) caps estimated usage per UTC day. Every call is checked against it before it is sent. Lower the value to be stricter.

### Keyframe experiment (FLUX.2 klein 4B)

Makes four calls: a 384×384 character reference, a text-only 720×1280 portrait, a reference-guided portrait, and a reference-guided 1280×720 landscape. Artifacts go to `outputs/experiments/keyframe_<UTC time>/`.

```powershell
python -m pipeline.experiment_keyframe
```

Without credentials it prints what to add and sends nothing.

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
