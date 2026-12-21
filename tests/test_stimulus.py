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


@pytest.mark.parametrize("kind", ["blob", "disc"])
def test_images(S, kind):
    k = S("STIMULUS._const")
    n = k["SIZE"]
    sh = S(f"(s => ({{ cover: Array.from(s.cover), shade: Array.from(s.shade) }}))(STIMULUS._shape('{kind}'))")
    cover, shade = np.array(sh["cover"]).reshape(n, n), np.array(sh["shade"]).reshape(n, n)
    assert cover.min() == 0 and cover.max() == 1 and abs(shade.max() - 1) < 1e-12 and shade.min() >= 0
    ii, jj = np.nonzero(cover > 0)                           # the shape stays inside its 2.5 deg box, clear of the room's edge
    assert ii.min() >= (n - k["BLOB_D"]) / 2 - 1 and ii.max() <= (n + k["BLOB_D"]) / 2 and jj.min() >= (n - k["BLOB_D"]) / 2 - 1
    assert 0.45 < (cover > 0.5).mean() / (np.pi * (k["BLOB_D"] / 2) ** 2 / n ** 2) <= 1.001
    if kind == "blob":
        assert 0.4 < shade[cover == 1].min() < 0.75           # shaded, but nowhere near black
    else:
        assert (shade[cover > 0] == 1).all()
    xy = [0.3, -0.6]
    im = S(f"(im => ({{ rgb: Array.from(im.rgb), log: im.log }}))(STIMULUS.image({json.dumps(xy)}, 0, null, {{ stimulus: '{kind}' }}))")
    rgb, col = np.array(im["rgb"]).reshape(n, n, 3), np.array(S(f"STIMULUS._rgbOf(STIMULUS._wOf({json.dumps(xy)}))"))
    assert np.allclose(rgb[0, 0], k["ROOM"]) and np.allclose(rgb[cover == 0], k["ROOM"])
    assert np.allclose(rgb[cover == 1], shade[cover == 1][:, None] * col)
    assert rgb.min() >= 0 and rgb.max() <= 1
    assert np.allclose(im["log"]["rgb"], col, atol=1e-6) and np.allclose(im["log"]["w"], np.array(xy) * k["W_RANGE"], atol=1e-6)
    # a pure function: the three images of a trial differ only in colour
    again = S(f"Array.from(STIMULUS.image({json.dumps(xy)}, 2, null, {{ stimulus: '{kind}' }}).rgb)")
    assert again == im["rgb"]
