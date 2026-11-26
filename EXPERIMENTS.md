# Experiments

## EXP-01: FLUX.2 klein 4B provider check (PENDING LIVE RUN)

- **Status:** code and tests are complete (87 passing, with mocked HTTP). **No live call has been made.** Credentials were not available when this was written.
- **Hypothesis:** the Cloudflare FLUX.2 klein 4B endpoint accepts a text-only request at 720×1280 and 1280×720, and a reference-guided request with `input_image_0`, and returns images of the requested size.
- **Change:** none. It is a provider check, not a tuning run. The run is capped at 4 sent calls, retries included, and each call is checked against the daily neuron limit first.
- **Expected result:** the portrait and landscape outputs match the requested dimensions, and the reference request is accepted.
- **Actual result:** not yet run.
- **Evidence:** will be `outputs/experiments/keyframe_<UTC>/` (PNG, metadata JSON, `summary.json`) and the matching lines in `runs.jsonl`.
- **Conclusion:** pending. Character consistency is **not** assumed. It must be judged from the images, with the reference shown next to each output.

Entries below use this format. Each entry must describe a real run:

```
## EXP-NN: title
Hypothesis:
Change:
Expected result:
Actual result:
Evidence: (path to outputs/ or logs/ file, runs.jsonl lines)
Conclusion:
```

Planned experiments (proposals, not results):

1. Character consistency with and without an approved golden reference image.
2. Image-to-video versus text-to-video for one scene.
3. Amharic narration pacing: measured audio length against the 7 to 7.5 second shot length.
4. Subtitle timing: one long subtitle per scene versus per-phrase subtitles.
5. Cache invalidation: change one shot prompt and confirm only that shot and the export regenerate.

## EXP-02: shot 8 historical prompt (completed, 2 calls)

- **Hypothesis:** a more specific 1540s Portuguese equipment description improves historical accuracy while keeping the character reference's face, hair and beard.
- **Change:** prompt only, from the earlier shot 8 wording to a description with a plain open-faced morion, buff coat with breastplate, bandolier with powder flasks and cross-hilt sword, and no gems, crests or modern items. Same character reference (`keyframe_20261126T153614Z/character_reference.png`), same seed (1008), 720×1280 and 1280×720.
- **Actual result:** both calls succeeded; actual sizes matched the requests; latency 6.92 s and 8.33 s; no content-safety rejection.
- **Evidence:** `outputs/experiments/shot8_historical_20261126T153948Z/` (two PNGs, two metadata JSONs, `summary.json`), and the matching lines in `runs.jsonl`.
- **Conclusion:** equipment is clearly more plausible for the 1540s (plain helmet, no gems, no modern items). Two limits remain. The landscape reads as a generic highland, not clearly Ethiopian. Character identity is only loosely similar to the reference: hair is hidden under the helmet, and the face doesn't match closely. The storyboard was not changed, and shot 8 remains `draft`.
