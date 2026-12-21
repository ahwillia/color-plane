"""The comparison with the published thresholds, on made-up data (no download)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analysis"))
import published as P          # noqa: E402
import sessions                # noqa: E402


def field():
    grid = np.linspace(-0.7, 0.7, 7)
    S = np.zeros((7, 7, 2, 2))
    for i, a in enumerate(grid):
        for j, b in enumerate(grid):
            s1, s2, th = 0.03 + 0.05 * abs(a), 0.05 + 0.08 * abs(b), 0.6 * a
            R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
            S[i, j] = R @ np.diag([s1 ** 2, s2 ** 2]) @ R.T
    return grid, S


def test_interpolation_and_relative_distance():
    grid, S = field()
    pts = np.array([[grid[2], grid[5]], [0.0, 0.0], [0.9, -0.9]])
    got = P.sigma_at(grid, S, pts)
    assert np.allclose(got[0], S[2, 5]) and np.allclose(got[1], S[3, 3]) and np.allclose(got[2], S[6, 0])
    assert list(P.inside(grid, pts)) == [True, True, False]
    mid = P.sigma_at(grid, S, [[(grid[2] + grid[3]) / 2, grid[4]]])[0]
    assert np.allclose(mid, (S[2, 4] + S[3, 4]) / 2)
    # a step to the edge of the ellipse along one of its axes has relative distance 1
    w, v = np.linalg.eigh(S[3, 3])
    assert np.allclose(P.relative_distance(S[3, 3][None], (np.sqrt(w[1]) * v[:, 1])[None]), 1)
    assert abs(P.p_correct(0) - 1 / 3) < 1e-12 and abs(P.p_correct(1) - 2 / 3) < 1e-12 and abs(P.p_correct(1.7, scale=1.7) - 2 / 3) < 1e-12


def test_fit_recovers_a_known_scale():
    rng = np.random.default_rng(0)
    for scale in (0.7, 1.0, 1.6):
        d = np.exp(rng.uniform(np.log(0.3), np.log(4), 3000))
        y = rng.random(3000) < P.p_correct(d, scale, 2.0)
        s, b = P.fit(d, y)
        assert abs(s / scale - 1) < 0.08 and abs(b - 2.0) < 0.4
        assert abs(P.fit(d, y, slope=2.0)[0] / scale - 1) < 0.08


def test_reading_sessions(tmp_path):
    head = dict(type="session", condition="blob", stimulus=dict(name="color-plane", version="color-plane-1", info=dict(w_range=0.95)))
    rows = [head,
            dict(type="trial", practice=True, is_catch=False, ref_xy=[0, 0], probe_xy=[1, 1], correct=True),
            dict(type="trial", practice=False, is_catch=True, ref_xy=[0, 0], probe_xy=[1, 1], correct=True),
            dict(type="trial", practice=False, is_catch=False, ref_xy=[0.2, -0.4], probe_xy=[0.3, -0.4], correct=False),
            dict(type="warning", code="x")]
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    ref, comp, y, meta = sessions.load([str(p), str(p)])
    assert ref.shape == (2, 2) and np.allclose(ref[0], [0.19, -0.38]) and np.allclose(comp[0], [0.285, -0.38]) and list(y) == [0, 0]
    assert meta["files"] == 2
