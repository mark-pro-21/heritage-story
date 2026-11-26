# Costs

Figures are estimates from published list prices, stored on each success line in `runs.jsonl`. They are not a confirmed invoice. Gemini also lists a free tier for this model, so the speech charge may be zero. Check the provider dashboards before quoting a bill.

Image estimates use Cloudflare's published FLUX.2 klein 4B rates: 26.05 neurons per output tile, 5.37 neurons per input tile, $0.011 per 1,000 neurons. Tiling is assumed to be ceil(width/512) × ceil(height/512). Cloudflare did not state that rounding rule.

## Image calls that succeeded

| Call | Latency | Estimate |
|---|---|---|
| Character reference 384×384 | 9.2 s | $0.000287 |
| Text-only portrait 720×1280 | 10.9 s | $0.001719 |
| Reference portrait | 7.9 s | $0.001778 |
| Reference landscape 1280×720 | 8.0 s | $0.001778 |
| Shot 8 historical portrait | 6.9 s | $0.001778 |
| Shot 8 historical landscape | 8.3 s | $0.001778 |
| **Six successes** | | **$0.0091** |

Failed calls (SSL, safety refusals) were not billed in this table. They are in `runs.jsonl`.

## Speech

Published Standard rate used for the estimate: $0.50 per 1M text tokens and $9 per 1M audio tokens.

| Call | Audio | Latency | Estimate |
|---|---|---|---|
| Scene 1 experiment, voice Charon | 10.47 s | 21.3 s | $0.00239 |
| Scene 2 | 8.11 s | 7.4 s | $0.001854 |
| Scene 3 | 10.06 s | 8.7 s | $0.002295 |
| Scene 4 | 9.65 s | 8.1 s | $0.002201 |
| Scene 5 | 3.77 s | 6.0 s | $0.000861 |
| Scene 6 | 9.36 s | 10.1 s | $0.002139 |
| **Speech total** | | | **$0.0117** |

Scene 1's production file was adopted from the experiment take, so it was not generated a second time.

## Local work

Radio-cut assembly and the film export use FFmpeg on this machine. Cost is zero. The music bed is synthesised locally. Cost is zero.

## Cap

`DAILY_NEURON_LIMIT` defaults to 10,000 neurons per UTC day. `pipeline/budget.py` refuses an image call that would cross it. The successful image calls above are a few hundred neurons, well under that cap.
