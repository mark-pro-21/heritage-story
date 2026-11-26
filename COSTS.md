# Costs

**No costs or latency have been measured yet.** No provider has been called. The table below will be filled from `runs.jsonl` once real runs happen. Estimates are labelled as estimates.

## Estimates: FLUX.2 klein 4B keyframe experiment (not measured)

Based on Cloudflare's published rates: 26.05 neurons per 512×512 output tile, 5.37 neurons per input tile, $0.011 per 1,000 neurons. Tiling is assumed to be ceil(width/512) × ceil(height/512); Cloudflare does not state a rounding rule for these sizes.

| Call | Size | Reference inputs | Output tiles | Neurons (est.) | USD (est.) |
|---|---|---|---|---|---|
| character_reference | 384×384 | none | 1 | 26.05 | 0.00029 |
| text_only_portrait | 720×1280 | none | 6 | 156.30 | 0.00172 |
| reference_portrait | 720×1280 | 1 × 384×384 | 6 | 161.67 | 0.00178 |
| reference_landscape | 1280×720 | 1 × 384×384 | 6 | 161.67 | 0.00178 |
| **Total** | | | | **505.69** | **0.00556** |

The whole experiment is about 5% of the 10,000-neuron free daily allocation. These are estimates until the dashboard confirms them.

| Stage | Provider / model | Calls | Measured latency (s) | GPU minutes | Measured cost | List-price estimate |
|---|---|---|---|---|---|---|
| Keyframes | not yet chosen | 0 | not measured | n/a | not measured | not estimated |
| Moving shots | not yet chosen | 0 | not measured | not measured | not measured | not estimated |
| Music | not yet chosen | 0 | not measured | n/a | not measured | not estimated |
| Narration | not yet chosen | 0 | not measured | n/a | not measured | not estimated |
| Story and prompts | not yet chosen | 0 | not measured | n/a | not measured | not estimated |
