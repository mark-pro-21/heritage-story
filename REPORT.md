# Report: The Sacrifice of Hashenge

Assignment 1. The public repository is the code. This file is the report.

## What film was created

A 63-second historical short, *The Sacrifice of Hashenge*. It follows Cristóvão da Gama's 1541–1543 campaign in the Ethiopian Highlands with Empress Sabla Wangel and Emperor Gelawdewos, against Imam Ahmad. Six scenes, twelve shots, and a 3-second end card. Narration is Amharic. Subtitles are English. The same `storyboard.json` produces a 16:9 film and a 9:16 film.

The pictures in the exported films are licensed and owner-supplied stills, including a Lake Hashenge photograph, with a slow camera move. They are not approved character keyframes. The end card states that the film was made with AI-assisted tools.

Regenerate both films, without a new API call, with:

```powershell
python main.py
```

## Who the audience is

Primary: Amharic-speaking Ethiopian viewers who care about Ethiopian history and heritage. Secondary: international viewers who follow the English subtitles. The 9:16 export is for a vertical feed. The 16:9 export is for a horizontal player.

## Feedback from the audience

No audience test has been run. Three viewers were planned. None have watched the cut, so there is no audience feedback to report. Inventing reactions would make the report false.

What was reviewed instead is the historical text. Castanhoso's account (Whiteway, 1902, pp. 67–68) describes the king cutting off Cristóvão's head. It does not describe a demand that he renounce his faith. That check is in `HISTORY_CHECKS.md`.

## What changed because of feedback

Nothing changed because of an audience. No audience has seen it.

The narration of the sacrifice scene was changed because of the source check above, so the film does not claim a faith refusal the source does not support. A jewelled crown was removed from the Sabla Wangel reference because no source supports it. The film length in `storyboard.json` is 63 seconds, which is what the shot durations add up to.

## Hardest technical challenge

Keeping one timeline honest across narration, subtitles, music, and two picture sizes, and not spending money twice.

The first mix dropped the music as soon as a narration file ended, because the sidechain compressor stopped with the speech. A second problem was loudness: FFmpeg's linear loudness normaliser refused the required gain and fell back to a dynamic gain that pumped. Separately, a waist-up figure composited on Lake Hashenge read as a body floating on the water.

## How it was solved

The narration is padded to the full film length before it is used as the sidechain key, so the bed continues. Loudness is one constant gain toward −16 LUFS plus a peak limiter, then a second measurement if the limiter pulled the level down. Placement on the lake is rejected when the missing lower body would be visible. Tests cover that rejection.

Speech is cached per scene from the model, the voice, and the exact Amharic text. `python main.py` rebuilds the cut and both films from that cache and does not call Gemini. `runs.jsonl` records every provider call. A content refusal is stored as a permanent failure and is not retried in a loop.

## One suggested practice that helped

Dry-run first. `python -m pipeline narration` prints whether each scene would be generated or reused, and it sends nothing. The cache then makes a one-scene change obvious: only the edited scene leaves the `reused` state. That is the evidence the walkthrough needs, and it is what stopped a second paid call for scene 1.

## One suggested practice that did not help

Asking one image model to invent a whole historical scene, including a real place and a consistent person. The Ethiopian battlefield prompt was refused twice by the provider. Even the calls that succeeded did not hold a verified costume. Splitting character, landscape, and composite was the useful path. "Generate the film in one prompt" was not.

## Extra experiments

- Four-call FLUX.2 klein keyframe probe. Three SSL failures, one safety refusal, then four successful frames.
- Shot 8 historical prompt, same seed and reference, both aspect ratios. Images only. Costume still unverified.
- Ethiopian-setting prompt. Two permanent safety refusals. No image saved.
- Local composite on the Lake Hashenge photograph: scale, horizon, land mask, lighting. Lighting was not good enough to approve.
- Gemini TTS on scene 1, then scenes 2–6, voice Charon.

## What I would improve next

1. A native Amharic review of all six scenes before anyone calls the voice final.
2. An audience test with at least three primary viewers, and changes written down from what they actually say.
3. An original score, with its licence recorded in `ETHICS.md`. The current bed is a local drone, not an AI score.
4. Approved character references and keyframes so the stills can be replaced.
5. Resolve the Vasco da Gama shot. He died in 1524, so he cannot appear as a living man in 1541.
