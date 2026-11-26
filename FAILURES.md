# Failures

## FAIL-01 SSL errors on the first keyframe calls

- **What happened:** Three character-reference calls failed in under a second with `TransientError: SSLError` (`runs.jsonl`, 13:30 UTC).
- **Handling:** The retry helper treats this as transient. A later run reached the provider.
- **Fix in the pipeline:** `pipeline/retry.py` retries transient errors with backoff and stops on a permanent error.

## FAIL-02 Provider safety refusal

- **What happened:** A character-reference call returned HTTP 400, code 3030, "Your output has been flagged" (15:34 UTC).
- **Handling:** Classified as permanent. Not retried in a loop.
- **What changed:** The same step succeeded on a later run with the same logged parameters. The refusal is kept in the log. A refusal is not edited out.

## FAIL-03 Ethiopian battlefield prompt refused twice

- **What happened:** `ethiopia_portrait` was flagged twice (15:41 and 15:43 UTC). No file was written.
- **Handling:** Stopped. The experiment is recorded in `EXPERIMENTS.md`. The film does not depend on those frames.
- **Fix:** Permanent errors fail immediately and are written to `runs.jsonl`.

## FAIL-04 Music disappeared after the narration ended

- **What happened:** Sidechain compression stopped when the narration stream ended, so the music bed vanished for the rest of the cut.
- **Fix:** The narration is padded to the full film length before it is split into the sidechain key and the mix. Measured on 2026-11-26. See `radio_cut_filter` in `pipeline/assemble.py`.

## FAIL-05 Loudness normaliser pumped the mix

- **What happened:** FFmpeg `loudnorm` in linear mode refused when the required gain would pass the true-peak ceiling, then fell back to dynamic gain. The mix pumped.
- **Fix:** One constant gain toward −16 LUFS, then a peak limiter. A second measurement corrects the gain if limiting pulled the integrated loudness down. The target tolerance is 0.5 LU.

## FAIL-06 Figure floating on the lake

- **What happened:** A waist-up cut-out placed near the shore read as a body floating over water, with a detached shadow.
- **Fix:** Horizon placement rejects a figure whose missing lower body would be visible, unless a documented occluder covers that gap. Ground shadows are not drawn for that case. Tests are in `tests/test_composite_prototype.py` and `tests/test_shoreline.py`.

## FAIL-07 Historical wording

- **What happened:** An earlier scene 5 line said Cristóvão refused to renounce his faith. Castanhoso (Whiteway 1902, pp. 67–68) does not say that. He says the king cut off his head with his own hand. Scene 1's picture of Vasco da Gama as a living man in 1541 is also impossible: Vasco died in 1524.
- **Fix:** Scene 5 narration was changed, with approval, so it does not claim the faith refusal. The Vasco problem is still open in `HISTORY_CHECKS.md`. The jewelled crown on the Sabla Wangel reference has no source and is not used.

## Open

- No native Amharic review.
- No original score. The bed is a local drone.
- No approved keyframe, so the exported films are stills.
- The land mask is a colour heuristic, not a reviewed polygon.
