"""The published data of Hong et al. (2026, eLife, https://doi.org/10.7554/eLife.108943), from the paper's OSF
project (https://osf.io/k27js), and what this repository needs from them.

Nothing is redistributed here: files are downloaded on first use into analysis/cache/ (not committed). The OSF
project has no explicit licence, so cite the paper when using its data.

Coordinates are the paper's model space ("W space"), the square [-1, 1]^2.
"""
from __future__ import annotations

import ast
import csv
import json
import os
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
OSF = "https://api.osf.io/v2/nodes/k27js/files/osfstorage/"
SUBJECTS = (1, 2, 4, 6, 7, 8, 10, 11)          # the paper's eight observers
CARD_HALF_LOG2 = np.log(2.0)


def _json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def _listing(url):
    out = []
    while url:
        page = _json(url)
        out += page["data"]
        url = page["links"].get("next")
    return out


def fetch(subject, kind):
    """Path of a published file of one observer, downloading it if needed. kind: "thresholds" (the 66.7%-correct
    threshold ellipses on the paper's 7 x 7 grid) or "trials" (every trial)."""
    name = {"thresholds": f"Thres_ellipses_sub{subject}.csv", "trials": f"trial_data_pooled_by_type_sub{subject}.csv"}[kind]
    path = os.path.join(CACHE, name)
    if os.path.exists(path):
        return path
    os.makedirs(CACHE, exist_ok=True)
    folder = lambda items, n: next(i for i in items if i["attributes"]["name"] == n)["relationships"]["files"]["links"]["related"]["href"]
    items = _listing(folder(_listing(folder(_listing(OSF), "Organized data and model predictions")), f"sub{subject}"))
    link = next(i for i in items if i["attributes"]["name"] == name)["links"]["download"]
    print(f"downloading {name} from OSF")
    req = urllib.request.Request(link, headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(req, timeout=300) as r, open(path + ".part", "wb") as f:
        f.write(r.read())
    os.replace(path + ".part", path)
    return path


def _vec(text):
    return [float(v) for v in ast.literal_eval(text)]


def thresholds(subject):
    """(grid, Sigma): grid (7,) coordinates along each axis, Sigma (7, 7, 2, 2) with Sigma[i, j] the threshold
    ellipse at reference (grid[i], grid[j]): the comparison ref + d is at threshold where d' Sigma^-1 d = 1."""
    rows = list(csv.DictReader(open(fetch(subject, "thresholds"), newline="")))
    col = next(k for k in rows[0] if k.endswith("_org"))
    pts = np.array([_vec(r["grid_ref"]) for r in rows])
    grid = np.unique(np.round(pts[:, 0], 6))
    S = np.full((len(grid), len(grid), 2, 2), np.nan)
    for p, r in zip(pts, rows):
        S[np.argmin(abs(grid - p[0])), np.argmin(abs(grid - p[1]))] = np.array(ast.literal_eval(r[col]))
    assert np.isfinite(S).all()
    return grid, S


def trials(subject, kinds=("AEPsych", "MOCS")):
    """(ref, comparison, correct) of one observer's published trials: (n, 2), (n, 2), (n,)."""
    ref, comp, y = [], [], []
    for r in csv.DictReader(open(fetch(subject, "trials"), newline="")):
        if r["TrialType"].startswith(tuple(kinds)):
            ref.append(_vec(r["xref"])); comp.append(_vec(r["x1"])); y.append(int(r["y"]))
    return np.array(ref), np.array(comp), np.array(y)


def sigma_at(grid, S, ref):
    """Threshold ellipses at reference points (n, 2), by bilinear interpolation of the published grid. Points
    outside the grid take the value at its nearest edge; inside(grid, ref) says which points those are."""
    ref = np.atleast_2d(ref)
    t = np.clip((ref - grid[0]) / (grid[1] - grid[0]), 0, len(grid) - 1 - 1e-9)
    i = np.floor(t).astype(int); f = t - i
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1])
            out = out + w[:, None, None] * S[i[:, 0] + a, i[:, 1] + b]
    return out


def inside(grid, ref):
    return (np.abs(np.atleast_2d(ref)) <= grid[-1] + 1e-9).all(1)


def relative_distance(Sigma, delta):
    """How far a step is in units of the published threshold in its direction: 1 = on the threshold ellipse."""
    return np.sqrt(np.einsum("ni,nij,nj->n", delta, np.linalg.inv(Sigma), delta))


def p_correct(d, scale=1.0, slope=2.0):
    """Proportion correct in the three-alternative task at relative distance d: 1/3 at d = 0, 2/3 at d = scale."""
    return 1 / 3 + (2 / 3) * (1 - np.exp(-np.log(2) * (np.asarray(d, float) / scale) ** slope))


def fit(d, y, slope=None):
    """Maximum-likelihood (scale, slope) of p_correct for relative distances d and answers y (1 = correct). With
    `slope` given, only the scale is fitted. scale = 1 means thresholds equal to the published ones."""
    d, y = np.asarray(d, float), np.asarray(y, float)

    def nll(scale, sl):
        p = np.clip(p_correct(d, scale, sl), 1e-6, 1 - 1e-6)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()

    scales = np.exp(np.linspace(np.log(0.2), np.log(8), 241))
    slopes = [slope] if slope is not None else np.linspace(0.8, 4, 65)
    grid = np.array([[nll(s, b) for b in slopes] for s in scales])
    i, j = np.unravel_index(grid.argmin(), grid.shape)
    return float(scales[i]), float(slopes[j])
