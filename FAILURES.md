# Failures

No runtime failures have been recorded yet, because no provider has been called.

Failures found so far, in the storyboard source material (not runtime):

| Item | What is wrong | Status |
|---|---|---|
| Scene 1 visual | Showed Vasco da Gama as a living explorer. He died in Cochin on 24 December 1524 ([Britannica](https://www.britannica.com/biography/Vasco-da-Gama); [Wikipedia](https://en.wikipedia.com/wiki/Vasco_Da_Gama)), before the 1541–43 campaign. | Resolved. User approved a portrait or old map of Vasco and a focus on Estêvão handing the sword to Cristóvão. Storyboard updated. Keyframes still need review. |
| Scene durations | Six 15-second scenes leave no room for the 3-second end card. | Resolved in the draft: 12 shots of about 7 seconds plus a 3-second end card = 90 seconds. |
| Force sizes | Sources give about 400 Portuguese musketeers, though one source says about 290 were at Wofla. Gragn's force had about 2,900 musketeers, of which about 900 were Ottoman Turks ([Wikipedia: Cristóvão da Gama](https://en.wikipedia.org/wiki/Crist%C3%B3v%C3%A3o_da_Gama); [Battle of Wofla](https://en.wikipedia.org/wiki/Battle_of_Wofla)). | Partly supported. The "900 Ottoman musketeers" claim matches, but the film should say the force was larger than 900 overall. Figures need your approval before the narration changes. |
| Ofla date | Battle of Wofla (Ofla) was fought on 28 August 1542 near Lake Ashenge ([Battle of Wofla](https://en.wikipedia.org/wiki/Battle_of_Wofla)). | Supported. Matches "August 1542". |
| Wayna Daga timing | Battle of Wayna Daga was fought on about 21 February 1543, and Gragn was killed there ([Battle of Wayna Daga](https://en.wikipedia.org/wiki/Battle_of_Wayna_Daga)). From 28 August 1542 to 21 February 1543 is about six months. | Supported. "Six months later" is acceptable. My earlier note saying "about five months" was wrong. |
| Execution of Cristóvão | Sources agree that he was captured after Wofla and that Gragn personally had him executed around 29 August 1542. One source says he was beheaded in 1541, which conflicts with the others. None of the sources I checked say he was offered the chance to renounce his faith, which is the claim in the narration. | Resolved for narration (see the execution row below). Faith question still open. |
| "Ottoman artillery" (scene 4) | Sources describe Ottoman-supported musketeers, not artillery. | Resolved. User approved "Ottoman musketeers" (ጠመንጃ ያዦች) on 2026-11-26. Applied to storyboard.json. |
| Execution wording (scene 5) | The original "refused to renounce his faith" is not in Castanhoso's account (Whiteway 1902, pp. 67–68). Castanhoso records that the King cut off his head with his own hand. | Resolved. User approved "put to death" wording. The faith question stays open in HISTORY_CHECKS.md. |
| "Winning early victories" (scene 2) and "heavy rains halted their march" (scene 3) | Not confirmed. Castanhoso p. 9 mentions winter and advice to wait in an earlier city, which is not the same as a halt at Lake Ashenge. | Open. Kept as written, marked unverified/partially supported. Castanhoso's early engagements not yet checked. |
| Sabla Wangel reference image | The jewelled crown has no source. My search found no description of 16th-century Ethiopian royal regalia for her. The style note forbids fantasy crowns. | Open. Needs a historian or a manuscript source before the reference is approved. |

Template for runtime failures:

```
## FAIL-NN: short title
Stage / shot:
Symptom:
Evidence: (log line or runs.jsonl entry)
Attempted fixes:
Resolution or workaround:
```

## FAIL-02: content-safety rejection on the Ethiopian-setting prompt (2026-11-26)

- **Stage / call:** keyframe experiment, `ethiopia_portrait` (720×1280), reference-guided. One of two approved calls was used. The `ethiopia_landscape` call was not sent.
- **Symptom:** HTTP 400, Cloudflare code 3030, "Your output has been flagged. Please choose another prompt / input image combination."
- **Handling:** the run stopped at the first failure, as designed. The failure is a permanent error, so it was not retried. It is recorded in `runs.jsonl` and in `outputs/experiments/ethiopia_setting_20261126T154125Z/summary.json`.
- **Likely cause (not confirmed):** the prompt added terms not in the shot 8 prompt that passed: "gunsmoke", "matchlock muskets", "Adal soldiers" with "hide shields" and "spears". Cloudflare doesn't say which element triggered the filter.
- **Status:** open. Retrying needs a new approval, because the approved limit was two calls and one was used. A revised prompt would also need approval.

## FAIL-03: content-safety rejection on the revised Ethiopian-setting prompt (2026-11-26)

- **Stage / call:** keyframe experiment `ethiopia_setting_20261126T154252Z`, call 1 `ethiopia_portrait` (720×1280), reference-guided, seed 1008. Approved two-call run; the rule was to stop on the first rejection. The landscape call was not sent. No automatic retry was made.
- **Symptom:** HTTP 400, Cloudflare code 3030, "Your output has been flagged. Please choose another prompt / input image combination."
- **Prompt change in this attempt:** removed gunsmoke, matchlock muskets, and weapon detail (as approved). Kept the Ethiopian terrain, Adal and Ethiopian highland soldiers' clothing, the Portuguese armour direction, and the same character reference.
- **What this rules out:** the removed weapon and smoke terms alone are not enough to pass the filter. The first Ethiopia attempt (FAIL-02) and this one were both rejected, while shot 8 (historical armour, reference-guided) passed.
- **Likely causes (not confirmed):** the combination of a reference-guided image with a scene of several Ethiopian and Adal soldiers, the named Adal forces, or the terrain-and-soldiers wording. Cloudflare does not say which element triggers the filter.
- **Evidence:** `outputs/experiments/ethiopia_setting_20261126T154252Z/summary.json` and the matching failure line in `runs.jsonl`.
- **Status:** open. No further calls are authorised. A diagnostic step needs a separate decision.

## FAIL-04: slow model download during the compositing prototype (2026-11-26)

- **Stage:** local background removal for the shot 8 compositing prototype (no API calls).
- **Symptom:** the default `u2net` model (176 MB) downloaded at roughly 20–30 kB/s, with an estimated one hour remaining.
- **Handling:** the download was stopped. The smaller `u2netp` model (4.6 MB) was used instead. It is less precise, and this is recorded in `SHOT8_PROTOTYPE.md`.
- **Status:** resolved for the prototype. The larger model is needed for a production-quality mask.
