# Experiments

Each row is something that was actually run. Costs are estimates from published rates, recorded in `runs.jsonl`. The dashboard bill was not confirmed.

## EXP-01 Keyframe probe (FLUX.2 klein 4B)

- **Question:** Can one character reference keep a face stable across a portrait and a landscape?
- **Change:** Four calls, seed 1008 for the shot and 7001 for the reference. Sizes 384×384, 720×1280, 720×1280 with the reference, 1280×720 with the reference.
- **Result:** The first three attempts failed on SSL. The next attempt was refused by the provider's safety filter (HTTP 400, code 3030). A later run of the same four steps succeeded. Outputs are under `outputs/experiments/keyframe_20261126T153614Z/`. Latency on the successful calls was about 8–11 seconds.
- **Decision:** Do not generate the whole film in one call. Keep a reference image and a per-shot prompt. Do not treat these frames as approved.

## EXP-02 Shot 8 historical prompt

- **Question:** Does a plainer 1540s equipment description beat the earlier shot 8 wording, with the same reference and seed?
- **Change:** Prompt only. Same character reference, seed 1008, both aspect ratios.
- **Result:** Both calls succeeded (`shot8_historical_20261126T153948Z`). The costume is still not historically verified. `COSTUME_REFERENCES.md` says the buff coat, bandolier, and morion are not supported for the 1540s by the sources checked.
- **Decision:** Prompt wording is not evidence. The composite prototype uses a licensed landscape and this generated figure only as a method test.

## EXP-03 Ethiopian setting on the same character

- **Question:** Will a more specific Ethiopian battlefield prompt pass the provider and stay consistent with the reference?
- **Result:** Two calls, both permanent refusals (HTTP 400, output flagged, code 3030). No image was saved. Logged in `runs.jsonl` at 15:41 and 15:43 UTC.
- **Decision:** Stop. Do not keep retrying a refused prompt. A content refusal is permanent.

## EXP-04 Local composite, land, and light

- **Question:** Can a generated figure be placed on a real Lake Hashenge photograph at a believable scale, on land, without a lighting mismatch?
- **Change:** No API. U2Net and U2NetP masks, a horizon placement, a colour land mask, and a lighting match.
- **Result:** Distant placement over water is rejected, including a waist-up figure that looked as if it were floating. The lighting trial was not good enough to approve. The Lake Hashenge mask is a colour heuristic, not a hand-reviewed polygon.
- **Decision:** The provisional film may use the Lake Hashenge composite as a still. It is not the visual standard for the finished film.

## EXP-05 Narration voice

- **Question:** Does Gemini TTS (Charon) produce usable Amharic for scene 1 inside that scene's window?
- **Result:** One call. 10.47 s WAV, latency 21.3 s, estimated $0.0024. It fits scene 1. Scenes 2–6 were generated later, one call each, and cached. Every take is `human_review=pending`. No native speaker has signed them off.
- **Decision:** Keep the cache. Do not regenerate a scene whose text has not changed.
