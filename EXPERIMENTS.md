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
