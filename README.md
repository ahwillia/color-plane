# color-plane

A browser version of the colour discrimination experiment of Hong et al. (2026), *Comprehensive characterization of
human color discrimination thresholds*, eLife ([doi:10.7554/eLife.108943](https://doi.org/10.7554/eLife.108943)).
Its purpose is to check the web task ([oddity](https://github.com/ahwillia/oddity)) against a published result:
if thresholds measured here match the paper's, the task, the displays and the trial placement are working.

- **Task:** three shapes, two the same colour and one different; pick the odd one.
- **Stimulus space:** the paper's model space ("W space"), a square mapped onto the isoluminant plane through its
  monitor's grey point. This app covers |W| ≤ 0.95 of the paper's |W| ≤ 1.
- **Check:** `analysis/compare.py` scores your trials against the paper's published threshold ellipses. No model
  fitting is needed and a few hundred trials give a first answer.

## Running it

Open `index.html` from a web server (or the hosted page), enter a subject name and press Start. Each session
begins with the core's two display checks (screen size with a bank card, gamma by brightness matching); both are
only recorded. At the end the session is downloaded as a `.jsonl` file.

Address options: `?stimulus=disc` (flat discs instead of shaded blobs), `&trials=200`, `&subject=…&lock=1`,
`&card_match=off`, `&gamma_match=off`. `?check=1` tests the stimulus set and lists its fingerprints.

**Viewing distance.** The paper's blobs were 2.5° across. Here a blob is 194 device pixels across, so its size
depends on the screen. For 2.5°, sit at 17.4 × the image width in millimetres that the size check saves
(`card_match.image_mm` in the session header). Rough values:

| screen | blob width | distance for 2.5° |
|---|---|---|
| MacBook Retina (about 10 device px per mm) | 19 mm | 45 cm |
| 27-inch 4K (about 6.4 px per mm) | 30 mm | 70 cm |
| 24-inch 1080p (about 3.6 px per mm) | 54 mm | 125 cm |

## Comparing with the paper

    pip install -r requirements.txt
    python analysis/compare.py data/*.jsonl

The first run downloads the paper's published trials and threshold ellipses from its OSF project
([osf.io/k27js](https://osf.io/k27js)) into `analysis/cache/`. Nothing from the paper is stored in this
repository; cite the paper when you use its data.

For each trial, the step from reference to comparison is divided by the published threshold in that direction at
that reference (the average of the paper's eight observers). If the app reproduces the paper, proportion correct
passes 2/3 where this relative distance is about 1. The script reports:

- **scale:** where your data pass 2/3, with a bootstrap interval. Thresholds here are `scale` × the published
  average.
- **the paper's observers:** the same number for each of the eight, from their own published trials. They range
  from 0.69 to 1.08, so a scale inside that range is a match.
- **long axis / short axis:** the scale for steps along each axis of the published ellipses. Similar values mean
  the ellipses' shape is reproduced, not only their size.
- a table and a plot (`compare.png`) of proportion correct against relative distance.

Only trials whose reference lies inside the paper's 7 × 7 threshold grid (|W| ≤ 0.7) are used, which is roughly
half of the trials this app places.

`analysis/to_hong_csv.py` writes sessions in the format of the paper's published trial files, for fitting the
full model with code written for those files (for example psyphy's `hong2025` loader).

## How colours are made

For a point (w1, w2) of W space (`stimulus.js`):

1. the paper's linear monitor RGB, from its published matrix: `dell = W_TO_DELL · [w1, w2, 1]`;
2. CIE 1931 XYZ in cd/m², from the paper's monitor calibration: `XYZ = DELL_TO_XYZ · dell`;
3. this display's linear RGB, taking it to be sRGB: `rgb = XYZ_TO_SRGB · XYZ · 0.45 / 95.34`.

So each colour has the chromaticity it had on the paper's monitor, and luminances keep their ratios: the paper's
grey point (95.3 cd/m²) is shown at 45% of display white, the square around each blob at the paper's 66.1 cd/m²
in proportion, and the screen background at its 116.8 cd/m² in proportion. The blob's shading multiplies the
colour (brightest point 1), which leaves its chromaticity unchanged.

Images are dithered (`dither: true`, oddity ≥ 0.5.0). This matters for the flat disc: with plain 8-bit rounding
the whole disc is off by typically 6%, and up to about 25%, of the published threshold. The shaded blob does not
need it, because its shading already spreads the pixels over many 8-bit values; it is dithered too so that the
two conditions are treated alike.

## What differs from the paper

| | paper | here |
|---|---|---|
| display | one calibrated monitor (primaries and gamma measured) | whatever the browser has, **assumed sRGB**; gamma is measured by matching but not applied |
| gamut | W square to ±1 | ±0.95 (sRGB is smaller than the paper's monitor) |
| colour transfer | exact on its monitor | through CIE 1931 XYZ; for another display's primaries the plane is isoluminant only approximately |
| stimulus | a Blender object rendered in Unity, floating in a lit cubic room | a shaded blob drawn by `stimulus.js` on a uniform grey square |
| size and distance | 2.5° blobs at 189 cm, chin rest | set by the screen and where the observer sits; screen size is recorded |
| layout | blob centres 3.7° apart | 3.9° apart when the blob is 2.5° |
| timing | fixation 0.5 s, blank 0.2 s, stimuli 1 s, feedback, 1.5 s between trials | the same without the 0.2 s blanks |
| feedback | sound and text | the fixation cross changes colour |
| trial placement | AEPsych (900 Sobol' trials, then adaptive), references in ±0.75 | interleaved staircases on Sobol' references and directions, references in ±0.95 |
| colour depth | 12 bits by spatial dithering in the renderer | 8 bits with a fixed dither pattern |

The first three rows are the ones that could make thresholds differ for reasons unrelated to the task. A display
that is colour-managed (recent Macs) or close to sRGB keeps them small; a wide-gamut display without colour
management will show more saturated colours than intended.

## Files

- `index.html`: loads the oddity core at a fixed version, then `stimulus.js`.
- `stimulus.js`: the stimulus set.
- `analysis/`: `compare.py`, `to_hong_csv.py`, and the loaders `published.py` and `sessions.py`.
- `tests/`: `python -m pytest tests` checks the colour arithmetic, the gamut, the blob, and the analysis.
