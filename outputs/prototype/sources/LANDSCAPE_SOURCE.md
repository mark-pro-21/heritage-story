# Landscape sources (local prototype; attribution must travel with each asset)

Every published composite that uses one of these images must include: the original author, the original source, the licence name, a link to the original image, a link to the licence, a statement that the image was modified, and distribution of the adapted image under the same licence.

## 1. lake_hashenge_cc_by_sa_3.0.jpg
- Original: Lake Hashenge, Ofla, Tigray, Ethiopia. Wikimedia Commons, File:Lake_Hashenge.jpg, https://commons.wikimedia.org/wiki/File:Lake_Hashenge.jpg
- Author: Melakuweb. Date: 29 October 2018. Source: "Own work".
- Licence: CC BY-SA 3.0, https://creativecommons.org/licenses/by-sa/3.0
- Original size: 712 x 469 px. Below 1920 px, so it is a low-resolution baseline only.

## 2. gheralta_02_cc_by_sa_3.0.jpg
- Original: Landscape in Gheralta Massif 02, Wikimedia Commons, https://commons.wikimedia.org/wiki/File:Landscape_in_Gheralta_Massif_02.jpg
- Author: Bernard Gagnon.
- Licence: Creative Commons Attribution-Share Alike 3.0 Unported (also offered under 2.5, 2.0 and 1.0 Generic), https://creativecommons.org/licenses/by-sa/3.0
- Original size: 2993 x 2076 px.

## 3. gheralta_01_cc_by_sa_3.0.jpg
- Original: Landscape in Gheralta Massif 01, Wikimedia Commons, https://commons.wikimedia.org/wiki/File:Landscape_in_Gheralta_Massif_01.jpg
- Author: Bernard Gagnon.
- Licence: Creative Commons Attribution-Share Alike 3.0 Unported (also offered under 2.5, 2.0 and 1.0 Generic), https://creativecommons.org/licenses/by-sa/3.0
- Original size: 3511 x 1080 px (panoramic; cropped to 16:9 for use).

## 4. tigray_escarpment_cc_by_sa_2.0.jpg
- Original: Tigray Escarpment, Ethiopia (9798417064), Wikimedia Commons, https://commons.wikimedia.org/wiki/File:Tigray_Escarpment,_Ethiopia_(9798417064).jpg
- Author: Rod Waddington from Kergunyah, Australia.
- Licence: Creative Commons Attribution-Share Alike 2.0 Generic, https://creativecommons.org/licenses/by-sa/2.0
- Original size: 6016 x 4016 px.

## Verification record (SHA-256 of the original files)

These four originals are kept locally in `outputs/prototype/sources/` and are NOT tracked in ordinary Git history (`outputs/` is git-ignored). Keep them for reproducibility. If a version-controlled copy is needed later, use Git LFS.

| File | Size (bytes) | SHA-256 |
|---|---|---|
| lake_hashenge_cc_by_sa_3.0.jpg | 48112 | bd75a3d110d19fe813525110221636b55cb051cd14af44a472274b439f9a5966 |
| gheralta_02_cc_by_sa_3.0.jpg | 1085049 | 1fe0d0a0583ab9640ed45e364cae0f8c912fccc4dcdd749b0efdac536612c719 |
| gheralta_01_cc_by_sa_3.0.jpg | 547014 | d571e69c65a90a2c1fa4127068ec698acdba9e5600d6b3110fdd68d9854437ce |
| tigray_escarpment_cc_by_sa_2.0.jpg | 1336637 | 17e13669c969ce49a9c517a28c2343a33aba0a51c52a7a236e90ab8746c9aa04 |

Note: `lake_hashenge_cc_by_sa_3.0.jpg` and its source record were force-added in commit `5ff9931`, before this decision. They are 48 KB. Removing them from history would require rewriting commits, which has not been done. They are not force-added from now on.
