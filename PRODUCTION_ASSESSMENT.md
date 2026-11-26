# Historical visual production assessment

Status: **assessment only.** No image-generation calls have been made since the Ethiopian-setting attempts were paused. Full 12-shot keyframe generation is not authorised. All 12 shots remain in `draft`.

Purpose: decide how to produce the film's visuals for historical accuracy and character consistency, given what the experiments have shown so far.

## 1. What the experiments established

| Evidence | Result | Source |
|---|---|---|
| Character reference (neutral portrait) | Usable for hair and beard; the face is only loosely consistent | `keyframe_20261126T153614Z` |
| Shot 8 historical prompt (portrait and landscape) | Best historical equipment so far: plain morion-type helmet, buff coat with breastplate, no gems or modern items. Some later-looking details remain. Environment reads as generic highland, not clearly Ethiopian | `shot8_historical_20261126T153948Z` (commit `d364477`) |
| Ethiopian-setting prompt, first attempt | Rejected by the content-safety filter (HTTP 400, code 3030) | FAIL-02 |
| Ethiopian-setting prompt, revised | Rejected again (HTTP 400, code 3030); stopped by rule | FAIL-03 |
| Cost | Estimated only; actual billing not confirmed | `COSTS.md` |

Conclusion so far: the model can produce plausible 1540s armour from a reference-guided prompt, but it has not produced an Ethiopian landscape and character together, and the filter blocks the scene combinations tried. Separating the character from the environment is the most promising route.

## 2. Requirements to meet

### 2.1 Ethiopian landscape reference

- Geography: highland terrain of northern Ethiopia (Tigray and the Lake Ashenge area). Features to check: flat-topped mountains (ambas), stepped escarpments, terraced fields, dry highland grass, acacia-type trees, highland lakes.
- Period: 1540s. Avoid visible modern roads, power lines, buildings, and vehicles.
- Sources: a licensed or public-domain photograph, or a landscape-only image generated and reviewed. Each source needs a licence entry in `ETHICS.md` before use.
- Status: **no landscape source selected yet.** Image URLs seen in the conversation have unknown licences and must not be used until checked.

### 2.2 Portuguese military character consistency

- Keep the neutral character reference as the identity anchor (hair, beard, face shape).
- Each shot needs the same character reference and a fixed seed set. Compare each output against the reference side by side before approval.
- Status: **partial.** The beard and hair are close. The face is not yet repeatable across outputs.

### 2.3 Historical costume and armour references

- Costume: plain morion-type helmet, buff leather coat, breastplate, leather straps. Avoid gems, crests, and decorative armour.
- Adal and Ethiopian soldiers: clothing from period descriptions and museum references, not generated decoration.
- Sources needed: museum or scholarly images or descriptions, with licences recorded.
- Status: **no reference set assembled yet.** The Castanhoso passages (HISTORY_CHECKS.md) describe events, not clothing, so costume needs separate sources.

### 2.4 Background compositing feasibility

Workflow, in order:

1. Generate or source the character on a plain background, since this is what the portrait experiments already produce.
2. Create a foreground mask (cut-out) of the character. Options: a free background-removal tool run locally, or a manual mask in an image editor.
3. Place the character over the approved landscape.
4. Match perspective, scale, and light direction. Match colour grading across the composite.
5. Check edges, hands, and the helmet line at the final size.

Feasibility: **not yet tested.** The tools for steps 2–5 are not installed. Each would need approval if it is a paid service. A local tool needs its licence checked.

Risks:
- Lighting mismatch between character and background is the most likely visible defect.
- Motion for later shots will need consistent masks frame to frame.

### 2.5 Production cost and workflow

- Image generation: about 0.0018 USD estimated per 720×1280 call with a reference. Actual billing not yet confirmed.
- Compositing: local tools have no API cost. Time per shot is not yet measured.
- Video (later): not assessed here.

## 3. Decisions needed before any further generation

1. Choose an Ethiopian landscape source: a licensed photograph, or a landscape-only generation (which needs a separate approval).
2. Approve the costume reference set, once sources are chosen and licensed.
3. Approve a compositing test on one shot, using the existing shot 8 character output, with no new API calls.
4. Decide whether the 12-shot production is worth pursuing at all, given the consistency and filter limits.

## 4. What this assessment does not cover

- Audience reaction, narration, music, and video. These are separate milestones.
- Any historical claim beyond what HISTORY_CHECKS.md records.
