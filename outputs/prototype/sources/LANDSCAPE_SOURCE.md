# Landscape sources (local prototype; attribution must travel with each asset)

Every published composite that uses one of these images must include: the original author, the original source, the licence name, a link to the original image, a link to the licence, a statement that the image was modified, and distribution of the adapted image under the same licence.

## 1. lake_hashenge_cc_by_sa_3.0.jpg
- Original: Lake Hashenge, Ofla, Tigray, Ethiopia. Wikimedia Commons, File:Lake_Hashenge.jpg, https://commons.wikimedia.org/wiki/File:Lake_Hashenge.jpg
- Author: Melakuweb. Date: 29 October 2018. Source: "Own work".
- Licence: CC BY-SA 3.0, https://creativecommons.org/licenses/by-sa/3.0
- Original size: 712 x 469 px. Below 1920 px, so it is a low-resolution baseline only.

## Verification record (SHA-256 of the original file)

The original is kept locally in `outputs/prototype/sources/` and is NOT tracked in ordinary Git history (`outputs/` is git-ignored). Keep it for reproducibility. If a version-controlled copy is needed later, use Git LFS.

| File | Size (bytes) | SHA-256 |
|---|---|---|
| lake_hashenge_cc_by_sa_3.0.jpg | 48112 | bd75a3d110d19fe813525110221636b55cb051cd14af44a472274b439f9a5966 |

Note: `lake_hashenge_cc_by_sa_3.0.jpg` and its source record were force-added in commit `5ff9931`, before this decision. They are 48 KB. Removing them from history would require rewriting commits, which has not been done. They are not force-added from now on.

## 2. gira_kahsu_film_adjusted.jpg (ግራ ካሕሱ / Gira Kahsu)

Used for Scene 2 (highland approach). Owner-supplied photograph of the exact Gira Kahsu climb (Alamata–Korem escarpment), adjusted for the provisional film.

- Source file: `gira_kahsu_owner_supplied.jpg` (owner-provided; licence = project owner).
- Adjusted file: `gira_kahsu_film_adjusted.jpg` via `pipeline/prepare_gira_kahsu.py`.
- Adjustments: cinematic crop, softened modern road paint, warm heritage colour grade, soft vignette. The winding escarpment and Raya valley remain the same place.
- Note: faint modern road geometry may still be visible; Stage 3 should prefer a period-safe plate or a carefully masked reconstruction.

Previously trialled (kept for attribution, no longer used in Scene 2): `gira_kahsu_korem_ashenge_route_cc_by_sa_2.0.jpg` (Adam Jones, CC BY-SA 2.0, Wikimedia Commons).

## 3. gragn_ahmed_film_adjusted.jpg (ግራኝ አህመድ)

Used for Scene 5 (sacrifice / confrontation). Owner-supplied historical sketch of Imam Ahmad ibn Ibrahim (Gragn), adjusted for the provisional film.

- Source file: `gragn_ahmed_owner_supplied.jpg` (owner-provided; licence = project owner).
- Adjusted file: `gragn_ahmed_film_adjusted.jpg` via `pipeline/prepare_gragn.py`.
- Adjustments: warm sepia grade, centered on a dark cinematic field for 16:9/9:16, soft vignette.
- Presentation: dignified portrait only. No graphic execution imagery.
- Label: artistic / historical illustration reference — not a verified contemporary portrait.

## 4. hashenge_finale_film_16x9.jpg / hashenge_finale_film_9x16.jpg

Used for Scene 6 (fruit of sacrifice / closing landscape). Owner-supplied lakeside Hashenge heritage image, prepared for PC and social formats.

- Source file: `hashenge_finale_owner_supplied.jpg` (owner-provided; licence = project owner).
- Adjusted via `pipeline/prepare_finale.py`: warm heritage grade, soft vignette.
- `hashenge_finale_film_16x9.jpg`: 1920×1080 for PC / YouTube.
- `hashenge_finale_film_9x16.jpg`: 1080×1920 for social / Reels / TikTok / Shorts.
- Note: the source includes modern resort / clothing details. Treat as a contemporary heritage closing image, not a 1540s reconstruction.
