"""stimulus.js, run from Python (V8, via mini-racer): the colour arithmetic, the gamut and the blob."""
import json
import os

import numpy as np
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MiniRacer = pytest.importorskip("py_mini_racer").MiniRacer

W_TO_DELL = np.array([[0.5, 0, 0.5], [-0.16296626, -0.07042182, 0.49999396], [0, 0.5, 0.5]])
DELL_TO_XYZ = np.array([[76.3851607076046, 66.8549386921218, 35.9786465286522],
                        [40.6520329584885, 134.474696124184, 15.5472959188311],
                        [5.5566653947149, 25.3201087264869, 186.445266904815]])
SRGB_TO_XYZ = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])


@pytest.fixture(scope="module")
def S():
    c = MiniRacer()
    c.eval("var window = globalThis;")
    c.eval("""var atob = function (s) {
      var A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/', out = [], buf = 0, bits = 0;
      for (var i = 0; i < s.length; i++) { var c = s[i]; if (c === '=') break;
        buf = ((buf << 6) | A.indexOf(c)) & 0xffffff; bits += 6;
        if (bits >= 8) { bits -= 8; out.push(String.fromCharCode((buf >> bits) & 255)); } }
      return out.join(''); };""")
    c.eval(open(os.path.join(ROOT, "blob_data.js")).read())
    c.eval(open(os.path.join(ROOT, "stimulus.js")).read())
    return lambda expr: json.loads(c.eval(f"JSON.stringify({expr})"))


def xyY(rgb):
    X = SRGB_TO_XYZ @ np.asarray(rgb)
    return X[0] / X.sum(), X[1] / X.sum(), X[1]


def test_colour_of_a_point(S):
    k = S("STIMULUS._const")
    for xy in ([0, 0], [1, 1], [-1, 0.3], [0.2, -0.9]):
        w = np.array(xy) * k["W_RANGE"]
        dell = W_TO_DELL @ [w[0], w[1], 1]
        XYZ = DELL_TO_XYZ @ dell
        rgb = np.array(S(f"STIMULUS._rgbOf(STIMULUS._wOf({json.dumps(xy)}))"))
        # the display (taken to be sRGB) shows the chromaticity the paper's monitor showed ...
        x, y, Y = xyY(rgb)
        assert abs(x - XYZ[0] / XYZ.sum()) < 2e-6 and abs(y - XYZ[1] / XYZ.sum()) < 2e-6
        # ... and luminance in the same ratio to the grey point, which is at PLANE_Y of display white
        assert abs(Y - k["PLANE_Y"] * XYZ[1] / k["GREY_Y"]) < 2e-6
        assert S(f"STIMULUS.describe({json.dumps(xy)})") == pytest.approx(dict(W1=w[0], W2=w[1]))
    assert abs(k["GREY_Y"] - 95.337) < 1e-3
    # the plane is isoluminant for the standard observer to within a few percent (it is exactly so in the paper's
    # cone space, which is not CIE 1931)
    Ys = [xyY(S(f"STIMULUS._rgbOf(STIMULUS._wOf([{a}, {b}]))"))[2] for a in (-1, 0, 1) for b in (-1, 0, 1)]
    assert max(Ys) / min(Ys) < 1.08


def test_whole_box_is_inside_srgb(S):
    g = np.linspace(-1, 1, 21)
    rgb = np.array([S(f"STIMULUS._rgbOf(STIMULUS._wOf([{a}, {b}]))") for a in g for b in g])
    assert rgb.min() > 0 and rgb.max() < 1
    k = S("STIMULUS._const")
    assert min(k["ROOM"] + k["BACKGROUND"]) > 0 and max(k["ROOM"] + k["BACKGROUND"]) < 1
    # the paper's full square is not: that is why W_RANGE < 1
    assert min(S("STIMULUS._rgbOf([1, 1])") + S("STIMULUS._rgbOf([1, -1])") + S("STIMULUS._rgbOf([-1, 1])") + S("STIMULUS._rgbOf([-1, -1])")) < 0


def test_surround_luminances_are_the_papers(S):
    k = S("STIMULUS._const")
    for rgb, (x, y, Y) in ((k["ROOM"], (0.302, 0.322, 66.1)), (k["BACKGROUND"], (0.306, 0.326, 116.8))):
        gx, gy, gY = xyY(rgb)
        assert abs(gx - x) < 1e-6 and abs(gy - y) < 1e-6 and abs(gY - k["PLANE_Y"] * Y / 95.337) < 1e-5


def maps(S, kind, k):
    n = S("STIMULUS._const")["SIZE"]
    m = S(f"(s => ({{ cover: Array.from(s.cover), shade: Array.from(s.shade), room: Array.from(s.room) }}))(STIMULUS._shape('{kind}', {k}))")
    return [np.array(m[key]).reshape(n, n) for key in ("cover", "shade", "room")]


@pytest.mark.parametrize("kind", ["blob", "disc"])
def test_images(S, kind):
    k = S("STIMULUS._const")
    n = k["SIZE"]
    xy = [0.3, -0.6]
    col = np.array(S(f"STIMULUS._rgbOf(STIMULUS._wOf({json.dumps(xy)}))"))
    for pos in range(3):
        cover, shade, room = maps(S, kind, pos)
        assert cover.min() == 0 and cover.max() == 1
        im = S(f"(im => ({{ rgb: Array.from(im.rgb), log: im.log }}))(STIMULUS.image({json.dumps(xy)}, {pos}, null, {{ stimulus: '{kind}' }}))")
        rgb = np.array(im["rgb"]).reshape(n, n, 3)
        assert np.allclose(rgb, (cover * shade)[..., None] * col + ((1 - cover) * room)[..., None] * np.array(k["ROOM"]))
        assert rgb.min() >= 0 and rgb.max() <= 1
        assert np.allclose(im["log"]["rgb"], col, atol=1e-6) and np.allclose(im["log"]["w"], np.array(xy) * k["W_RANGE"], atol=1e-6)
        again = S(f"Array.from(STIMULUS.image({json.dumps(xy)}, {pos}, null, {{ stimulus: '{kind}' }}).rgb)")
        assert again == im["rgb"]                             # a pure function of the point and the position


def test_disc(S):
    k = S("STIMULUS._const")
    n = k["SIZE"]
    cover, shade, room = maps(S, "disc", 0)
    assert (shade[cover > 0] == 1).all() and (room == 1).all()
    assert abs(cover.sum() / (np.pi * (k["BLOB_D"] / 2) ** 2) - 1) < 0.001
    for pos in (1, 2):                                        # the same at every position
        assert all(np.array_equal(a, b) for a, b in zip(maps(S, "disc", pos), (cover, shade, room)))


def test_blob_maps(S):
    k = S("STIMULUS._const")
    n = k["SIZE"]
    yy, xx = np.mgrid[:n, :n]
    all_cover = []
    for pos in range(3):
        cover, shade, room = maps(S, "blob", pos)
        full = cover == 1
        all_cover.append(cover)
        # the blob is about 2.5 deg in a 3.3 deg room, and clear of the room's edge
        ii, jj = np.nonzero(cover > 0.5)
        assert ii.min() > 4 and jj.min() > 4 and ii.max() < n - 5 and jj.max() < n - 5
        width, height = jj.max() - jj.min() + 1, ii.max() - ii.min() + 1
        assert 0.70 < width / n < 0.85 and 0.70 < height / n < 0.85
        # a colour's nominal value is the light from the central disc the paper measured: shade averages 1 there
        cy, cx = ii.mean(), jj.mean()
        spot = full & (np.hypot(yy - cy, xx - cx) < 0.27 * n / 2)
        assert abs(shade[spot].mean() - 1) < 0.02
        assert 0.2 < shade[full].min() and shade.max() < 1.25
        # the cube: back wall 1, side walls darker, nothing far brighter
        assert abs(np.median(room[cover == 0]) - 1) < 0.03 and 0.55 < room[cover == 0].min() and room.max() < 1.1
    # seen from different sides: the three positions' images are not the same
    assert np.abs(all_cover[1] - all_cover[2]).mean() > 0.005 and np.abs(all_cover[0] - all_cover[1]).mean() > 0.005


def test_brightest_blob_pixel_is_inside_srgb(S):
    g = np.linspace(-1, 1, 21)
    rgb = np.array([S(f"STIMULUS._rgbOf(STIMULUS._wOf([{a}, {b}]))") for a in g for b in g])
    top = max(maps(S, "blob", pos)[1].max() for pos in range(3))
    assert rgb.max() * top < 1 and top > 1.1
