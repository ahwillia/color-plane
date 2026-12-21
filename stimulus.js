// The isoluminant colour plane of Hong et al. (2026, eLife, https://doi.org/10.7554/eLife.108943), for the oddity
// core (https://github.com/ahwillia/oddity).
//
// Each image is a grey square (the paper's "room") holding one matte blob. The blob's surface colour is a point of
// the paper's model space ("W space"), the square [-1, 1]^2 that the paper maps onto the isoluminant plane through
// its monitor's grey point. Box coordinates here are W / W_RANGE: a box point (x, y) is W = W_RANGE * (x, y).
//
// Colour, step by step, for a W point (w1, w2):
//   1. the paper's linear monitor RGB:  dell = W_TO_DELL * [w1, w2, 1]          (the paper's published matrix)
//   2. CIE 1931 XYZ in cd/m^2:          XYZ  = DELL_TO_XYZ * dell               (the paper's monitor calibration)
//   3. this display's linear RGB:       rgb  = XYZ_TO_SRGB * XYZ * PLANE_Y / GREY_Y
// so every colour has the chromaticity it had on the paper's monitor, and luminances keep their ratios, with the
// paper's grey point (95.3 cd/m^2) shown at PLANE_Y of this display's white.
//
// What differs from the paper, and cannot be fixed in a browser:
//   - the display is ASSUMED to be sRGB (or colour-managed by the browser to behave as sRGB). It is not measured.
//   - sRGB is smaller than the paper's monitor gamut, so the plane is cut at |W| <= W_RANGE instead of 1.
//   - the blob is a stand-in drawn here, not the paper's Blender object rendered in Unity.
//   - the paper's observers sat 189 cm from the screen; here the size in degrees depends on the screen and distance.
window.STIMULUS = (() => {
  const SIZE = 128;                                        // the room: 3.3 deg in the paper
  const BLOB_D = SIZE * 2.5 / 3.3;                         // the blob's bounding box: 2.5 deg in the paper
  const W_RANGE = 0.95;                                    // largest centred W square inside the sRGB gamut is 0.97
  const PLANE_Y = 0.45;                                    // luminance of the paper's grey point, as a share of display white
  const W_TO_DELL = [[0.5, 0, 0.5], [-0.16296626, -0.07042182, 0.49999396], [0, 0.5, 0.5]];
  const DELL_TO_XYZ = [[76.3851607076046, 66.8549386921218, 35.9786465286522],
                       [40.6520329584885, 134.474696124184, 15.5472959188311],
                       [5.5566653947149, 25.3201087264869, 186.445266904815]];
  const XYZ_TO_SRGB = [[3.2404542, -1.5371385, -0.4985314], [-0.9692660, 1.8760108, 0.0415560], [0.0556434, -0.2040259, 1.0572252]];
  const ROOM_xyY = [0.302, 0.322, 66.1], BACKGROUND_xyY = [0.306, 0.326, 116.8];   // as measured in the paper
  const mul = (M, v) => M.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
  const GREY_Y = mul(DELL_TO_XYZ, [0.5, 0.5, 0.5])[1];                              // 95.34 cd/m^2
  const fromXYZ = XYZ => mul(XYZ_TO_SRGB, XYZ).map(v => v * PLANE_Y / GREY_Y);
  const fromxyY = ([x, y, Y]) => fromXYZ([x * Y / y, Y, (1 - x - y) * Y / y]);
  const wOf = xy => [W_RANGE * xy[0], W_RANGE * xy[1]];
  const dellOf = w => mul(W_TO_DELL, [w[0], w[1], 1]);
  const rgbOf = w => fromXYZ(mul(DELL_TO_XYZ, dellOf(w)));
  const ROOM = fromxyY(ROOM_xyY), BACKGROUND = fromxyY(BACKGROUND_xyY);
  const round = v => Math.round(v * 1e6) / 1e6;

  // ---- the blob: coverage (0 ... 1) and shading (0 ... 1, brightest point 1) per pixel, made once ----
  // A rounded solid whose outline radius varies with angle and whose surface has shallow bumps, lit from the front
  // and slightly above left (Lambertian, plus ambient light), seen straight on. `disc` is a flat uniform disc.
  const SUB = 4, AMBIENT = 0.45, LIGHT = (() => { const l = [-0.25, -0.35, 1], n = Math.hypot(...l); return l.map(v => v / n); })();
  const outline = t => 0.80 * (1 + 0.11 * Math.cos(2 * t + 0.6) + 0.07 * Math.cos(3 * t + 2.1) + 0.04 * Math.cos(5 * t + 4.0));
  function height(u, v) {                                  // u, v in units of the blob's half-size; < 0: outside
    const r = Math.hypot(u, v), rho = outline(Math.atan2(v, u));
    if (r >= rho) return -1;
    const bump = 1 + 0.10 * Math.cos(3.1 * u + 1.0) * Math.cos(2.7 * v - 0.4) + 0.06 * Math.cos(5.3 * u - 4.1 * v + 2.0);
    // The outline's shape fades in from the centre (weight t^2), so the top of the solid is smooth, not creased.
    const t2 = (r / rho) ** 2, q = t2 * t2 + (1 - t2) * (r / 0.80) ** 2;
    return 0.80 * Math.sqrt(Math.max(0, 1 - q)) * bump;
  }
  const shapes = {};
  function shape(kind) {
    if (shapes[kind]) return shapes[kind];
    const cover = new Float64Array(SIZE * SIZE), shade = new Float64Array(SIZE * SIZE), c = SIZE / 2, R = BLOB_D / 2, e = 1e-3;
    let top = 0;
    for (let i = 0; i < SIZE; i++) for (let j = 0; j < SIZE; j++) {
      let n = 0, s = 0;
      for (let a = 0; a < SUB; a++) for (let b = 0; b < SUB; b++) {
        const u = (j + (b + 0.5) / SUB - c) / R, v = (i + (a + 0.5) / SUB - c) / R;
        if (kind === "disc") { if (Math.hypot(u, v) < 1) { n++; s += 1; } continue; }
        const z = height(u, v);
        if (z < 0) continue;
        // surface normal from the height's slope (at the rim, where a neighbour is outside, the surface faces sideways)
        const zu = height(u + e, v), zv = height(u, v + e), zu0 = height(u - e, v), zv0 = height(u, v - e);
        let lam = 0;
        if (zu >= 0 && zv >= 0 && zu0 >= 0 && zv0 >= 0) {
          const gx = (zu - zu0) / (2 * e), gy = (zv - zv0) / (2 * e), len = Math.hypot(gx, gy, 1);
          lam = Math.max(0, (-gx * LIGHT[0] - gy * LIGHT[1] + LIGHT[2]) / len);
        }
        n++; s += AMBIENT + (1 - AMBIENT) * lam;
      }
      cover[i * SIZE + j] = n / (SUB * SUB); shade[i * SIZE + j] = n ? s / n : 0;
      top = Math.max(top, shade[i * SIZE + j]);
    }
    for (let p = 0; p < shade.length; p++) shade[p] /= top;
    return (shapes[kind] = { cover, shade });
  }

  return {
    name: "color-plane",
    version: "color-plane-1",
    title: "Colour odd-one-out",
    size: SIZE,
    axes: ["W1", "W2"],
    config: {
      gamma: "srgb", dither: true, aperture: "square", gap_px: 8,
      fixation_ms: 500, view_ms: 1000, blank_ms: 1500,                 // the paper's timing (its 0.2 s blanks are left out)
      n_trials: 500, break_every: 100,
      gamma_match: "log", card_match: "log",                           // both only recorded
      // Published thresholds are about 0.03 (centre) to 0.17 (corners) in W, so 0.2 starts above threshold nearly everywhere.
      interleaved: { alpha: 0.2 },
    },
    background: () => BACKGROUND,
    options: [
      { id: "stimulus", label: "Stimulus", value: "blob",
        choices: [["blob", "shaded blob (as in the paper)"], ["disc", "flat uniform disc"]] },
    ],
    condition: opt => `${opt.stimulus} | W range=${W_RANGE} | plane Y=${PLANE_Y}`,
    instructions: () => "On each trial you will see three coloured shapes, each in a grey square. "
      + "Two of them have the same colour and one has a slightly different colour.",
    image(xy, k, context, opt) {
      const w = wOf(xy), col = rgbOf(w), { cover, shade } = shape(opt.stimulus), rgb = new Float64Array(3 * SIZE * SIZE);
      for (let p = 0; p < SIZE * SIZE; p++) for (let ch = 0; ch < 3; ch++)
        rgb[3 * p + ch] = ROOM[ch] + cover[p] * (shade[p] * col[ch] - ROOM[ch]);
      return { rgb, log: { w: w.map(round), rgb: col.map(round) } };
    },
    describe: xy => { const w = wOf(xy); return { W1: w[0], W2: w[1] }; },
    info: () => ({ space: "Hong et al. (2026) model space -> paper's monitor RGB -> CIE 1931 XYZ -> sRGB (assumed, not measured)",
                   w_range: W_RANGE, plane_Y: PLANE_Y, grey_cd_m2: round(GREY_Y), room_rgb: ROOM.map(round),
                   background_rgb: BACKGROUND.map(round), blob_px: round(BLOB_D), W_TO_DELL, DELL_TO_XYZ, XYZ_TO_SRGB }),
    // What the images of each condition should be (index.html?check=1 lists them). The session will not start if
    // this browser makes different images. Update these, and `version`, when the stimuli change.
    fingerprints: {
      "blob | W range=0.95 | plane Y=0.45": "467a3d31e57bc0bd",
      "disc | W range=0.95 | plane Y=0.45": "d62e7330a490d14c",
    },
    _wOf: wOf, _dellOf: dellOf, _rgbOf: rgbOf, _shape: shape, _const: { SIZE, BLOB_D, W_RANGE, PLANE_Y, GREY_Y, ROOM, BACKGROUND },
  };
})();
