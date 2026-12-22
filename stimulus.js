// The isoluminant colour plane of Hong et al. (2026, eLife, https://doi.org/10.7554/eLife.108943), for the oddity
// core (https://github.com/ahwillia/oddity).
//
// Each image is one of the paper's three "rooms": an open-fronted grey cube holding a matte blob, seen from the
// paper's camera, so the top, bottom-left and bottom-right images show the same blob from slightly different
// angles. The blob is the paper's own object and the scene is rebuilt from its published Unity scene file
// (render/scene.py); the rendered maps are in blob_data.js. The blob's surface colour is a point of the paper's
// model space ("W space"), the square [-1, 1]^2 that the paper maps onto the isoluminant plane through its
// monitor's grey point. Box coordinates here are W / W_RANGE: a box point (x, y) is W = W_RANGE * (x, y).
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
//   - the scene is re-rendered here with simple matte shading, not by Unity; the cube's wall thickness and the
//     share of ambient light are chosen to resemble the paper's figures.
//   - the paper's observers sat 189 cm from the screen; here the size in degrees depends on the screen and distance.
window.STIMULUS = (() => {
  const SIZE = 128;                                        // the room: 3.3 deg in the paper
  const BLOB_D = SIZE * 2.5 / 3.3;                         // the blob's bounding box: 2.5 deg in the paper
  const W_RANGE = 0.95;                                    // largest centred W square inside the sRGB gamut is 0.97
  const PLANE_Y = 0.38;                                    // luminance of the paper's grey point, as a share of display white:
                                                           // the blob's brightest points are 1.21 x its nominal colour, which must fit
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

  // ---- per-pixel maps: cover (share of the pixel showing the shape), shade (its light relative to the nominal
  // colour), room (the surround's light relative to ROOM). pixel = cover * shade * colour + (1 - cover) * room * ROOM.
  // "blob": the paper's scene at position k, from blob_data.js (render/bake.py); shade is 1 on average over the
  // central disc where the paper measured the blob, so a colour's nominal value is the light from there.
  // "disc": a flat uniform disc on a uniform square, the same at every position.
  const maps = {};
  function bytes(b64) { const s = atob(b64), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return a; }
  function shape(kind, k) {
    const key = kind === "disc" ? "disc" : `blob${k}`;
    if (maps[key]) return maps[key];
    const cover = new Float64Array(SIZE * SIZE), shade = new Float64Array(SIZE * SIZE), room = new Float64Array(SIZE * SIZE);
    if (kind === "disc") {
      const SUB = 4, c = SIZE / 2, R = BLOB_D / 2;
      for (let i = 0; i < SIZE; i++) for (let j = 0; j < SIZE; j++) {
        let n = 0;
        for (let a = 0; a < SUB; a++) for (let b = 0; b < SUB; b++)
          if (Math.hypot(j + (b + 0.5) / SUB - c, i + (a + 0.5) / SUB - c) < R) n++;
        cover[i * SIZE + j] = n / (SUB * SUB); shade[i * SIZE + j] = n ? 1 : 0; room[i * SIZE + j] = 1;
      }
    } else {
      const D = window.BLOB_DATA;
      if (!D || D.size !== SIZE) throw new Error("blob_data.js is missing or has the wrong size");
      const P = D.positions[k], cv = bytes(P.cover), sh = bytes(P.shade), rm = bytes(P.room);
      for (let p = 0; p < SIZE * SIZE; p++) {
        cover[p] = cv[p] / 255;
        shade[p] = (sh[2 * p] + 256 * sh[2 * p + 1]) / D.scale;
        room[p] = (rm[2 * p] + 256 * rm[2 * p + 1]) / D.scale;
      }
    }
    return (maps[key] = { cover, shade, room });
  }

  return {
    name: "color-plane",
    version: "color-plane-2",
    title: "Colour odd-one-out",
    size: SIZE,
    axes: ["W1", "W2"],
    config: {
      gamma: "srgb", dither: true, aperture: "square", gap_px: 8,
      fixation_ms: 500, view_ms: 1000, blank_ms: 1500,                 // the paper's timing (its 0.2 s blanks are left out)
      n_trials: 500, break_every: 100, n_practice: 5,
      gamma_match: "log", card_match: "log",                           // both only recorded
      // Published thresholds are about 0.03 (centre) to 0.17 (corners) in W, so 0.2 starts above threshold nearly everywhere.
      // 25 references at a time (not 50), so the first ones retire sooner and later ones start near threshold.
      interleaved: { alpha: 0.2, K: 25 },                              // the core's staircases aim at 85% correct
      catch_distance: 0.5,                                             // attention checks: obvious, but not across the whole plane
    },
    background: () => BACKGROUND,
    options: [
      { id: "stimulus", label: "Stimulus", value: "blob",
        choices: [["blob", "the paper's blob in its room"], ["disc", "flat uniform disc on a uniform square"]] },
    ],
    condition: opt => `${opt.stimulus} | W range=${W_RANGE} | plane Y=${PLANE_Y}`,
    instructions: () => "On each trial you will see three coloured shapes, each in a grey box. "
      + "Two of them have the same colour and one has a slightly different colour.",
    image(xy, k, context, opt) {
      const w = wOf(xy), col = rgbOf(w), { cover, shade, room } = shape(opt.stimulus, k), rgb = new Float64Array(3 * SIZE * SIZE);
      for (let p = 0; p < SIZE * SIZE; p++) for (let ch = 0; ch < 3; ch++)
        rgb[3 * p + ch] = cover[p] * shade[p] * col[ch] + (1 - cover[p]) * room[p] * ROOM[ch];
      return { rgb, log: { w: w.map(round), rgb: col.map(round) } };
    },
    describe: xy => { const w = wOf(xy); return { W1: w[0], W2: w[1] }; },
    info: () => ({ space: "Hong et al. (2026) model space -> paper's monitor RGB -> CIE 1931 XYZ -> sRGB (assumed, not measured)",
                   w_range: W_RANGE, plane_Y: PLANE_Y, grey_cd_m2: round(GREY_Y), room_rgb: ROOM.map(round),
                   background_rgb: BACKGROUND.map(round), blob_px: round(BLOB_D), W_TO_DELL, DELL_TO_XYZ, XYZ_TO_SRGB }),
    // What the images of each condition should be (index.html?check=1 lists them). The session will not start if
    // this browser makes different images. Update these, and `version`, when the stimuli change.
    // What the images of each condition should be (index.html?check=1 lists them). The session will not start if
    // this browser makes different images. Update these, and `version`, when the stimuli change.
    fingerprints: {
      "blob | W range=0.95 | plane Y=0.38": "19e5174c448adb2a",
      "disc | W range=0.95 | plane Y=0.38": "5d20200c794b86f2",
    },
    _wOf: wOf, _dellOf: dellOf, _rgbOf: rgbOf, _shape: shape, _const: { SIZE, BLOB_D, W_RANGE, PLANE_Y, GREY_Y, ROOM, BACKGROUND },
  };
})();
