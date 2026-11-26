# Experiments

No experiments have been run yet. Entries will use this format, and every entry must describe a real run:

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
