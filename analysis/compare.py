"""Do thresholds measured with this web app match Hong et al. (2026)?

    python analysis/compare.py data/*.jsonl                  # prints a table, writes compare.png
    python analysis/compare.py data/*.jsonl --no-plot

Needs no model fitting, and works with a few hundred trials. For every trial, the step from reference to
comparison is expressed in units of the published threshold in that direction at that reference (1 = on the
published threshold ellipse, averaged over the paper's eight observers). If the app reproduces the paper, the
proportion correct passes 2/3 at a relative distance near 1. The fitted `scale` is where it does: thresholds
measured here are `scale` times the published average. The same number is computed for each of the paper's
observers from their own published trials, which shows how far apart individual observers are.

Only trials whose reference lies inside the published 7 x 7 grid (|W| <= 0.7) are used.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import published as P          # noqa: E402
import sessions                # noqa: E402

BINS = np.array([0, 0.4, 0.6, 0.8, 1.0, 1.25, 1.6, 2.0, 2.8, 4.0, 1e9])


def average_observer():
    grid, S = None, []
    for s in P.SUBJECTS:
        grid, Si = P.thresholds(s)
        S.append(Si)
    return grid, np.mean(S, axis=0)


def summarise(grid, S, ref, comp, y, slope=None, n_boot=0, rng=None):
    """Relative distances, the fitted scale (and slope), a bootstrap interval for the scale, and binned results."""
    ok = P.inside(grid, ref)
    d, y = P.relative_distance(P.sigma_at(grid, S, ref[ok]), (comp - ref)[ok]), y[ok]
    scale, sl = P.fit(d, y, slope)
    boot = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        boot.append(P.fit(d[i], y[i], sl)[0])
    rows = []
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        m = (d >= lo) & (d < hi)
        if m.sum():
            rows.append((lo, hi, int(m.sum()), float(y[m].mean()), float(np.median(d[m]))))
    # Is the shape of the ellipses right, not just their size? Fit the scale separately for steps along the
    # published ellipse's long axis and along its short axis.
    w, v = np.linalg.eigh(P.sigma_at(grid, S, ref[ok]))
    step = (comp - ref)[ok]
    along = np.abs(np.einsum("ni,ni->n", step, v[:, :, 1])) / np.linalg.norm(step, axis=1)
    axes = {}
    for name, m in (("long axis", along > np.cos(np.pi / 6)), ("short axis", along < np.sin(np.pi / 6))):
        axes[name] = (int(m.sum()), P.fit(d[m], y[m], sl)[0] if m.sum() >= 30 else float("nan"))
    return dict(n=int(len(y)), n_outside=int((~ok).sum()), pc=float(y.mean()), scale=scale, slope=sl,
                ci=tuple(np.percentile(boot, [2.5, 97.5])) if boot else None, rows=rows, axes=axes, d=d, y=y)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="session files downloaded from the web app (.jsonl)")
    ap.add_argument("--condition", default=None, help="use only sessions of this condition")
    ap.add_argument("--no-plot", action="store_true")
    ap.add_argument("--out", default="compare.png")
    a = ap.parse_args(argv)

    grid, S = average_observer()
    # The paper's observers, each scored against the same average ellipses with the same procedure.
    ref_obs, pooled_d, pooled_y = {}, [], []
    for s in P.SUBJECTS:
        r = summarise(grid, S, *P.trials(s))
        ref_obs[s] = r
        pooled_d.append(r["d"]); pooled_y.append(r["y"])
    slope = P.fit(np.concatenate(pooled_d), np.concatenate(pooled_y))[1]
    scales = np.array([P.fit(r["d"], r["y"], slope)[0] for r in ref_obs.values()])

    ref, comp, y, meta = sessions.load(a.files, a.condition)
    mine = summarise(grid, S, ref, comp, y, slope=slope, n_boot=500, rng=np.random.default_rng(0))

    print(f"{meta['files']} session file(s), {meta['kinds']}")
    print(f"{mine['n']} trials used ({mine['n_outside']} more had a reference outside |W| <= {grid[-1]:.1f}); "
          f"{100 * mine['pc']:.1f}% correct")
    print(f"\nthreshold scale relative to the published average observer (1 = the same thresholds):")
    print(f"  this data:          {mine['scale']:.2f}   (95% interval {mine['ci'][0]:.2f} to {mine['ci'][1]:.2f})")
    print(f"  paper's observers:  {scales.min():.2f} to {scales.max():.2f}   (" + ", ".join(f"{v:.2f}" for v in scales) + ")")
    for name, (n, sc) in mine["axes"].items():
        print(f"  steps along the published ellipse's {name}: {sc:.2f}   ({n} trials)")
    print(f"\n{'relative distance':>20} {'trials':>7} {'correct':>8} {'paper':>7}")
    allp_d, allp_y = np.concatenate(pooled_d), np.concatenate(pooled_y)
    for lo, hi, n, pc, _ in mine["rows"]:
        m = (allp_d >= lo) & (allp_d < hi)
        print(f"{lo:>9.2f} to {min(hi, 99):>6.2f} {n:>7d} {100 * pc:>7.0f}% {100 * allp_y[m].mean():>6.0f}%")

    if not a.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6, 4.2), dpi=200)
        x = np.linspace(0, 4, 200)
        for s, r in ref_obs.items():
            pts = [(md, pc) for _, _, n, pc, md in r["rows"] if n >= 20]
            ax.plot(*zip(*pts), color="0.75", lw=1, zorder=1)
        ax.plot([], [], color="0.75", lw=1, label="paper's observers")
        ax.plot(x, P.p_correct(x, mine["scale"], slope), color="C0", lw=1.5, label=f"fit to this data (scale {mine['scale']:.2f})")
        for _, _, n, pc, md in mine["rows"]:
            se = np.sqrt(max(pc * (1 - pc), 1e-4) / n)
            ax.errorbar(md, pc, yerr=se, fmt="o", color="C0", ms=4, lw=1, zorder=3)
        ax.axhline(2 / 3, color="k", lw=0.5, ls=":"); ax.axvline(1, color="k", lw=0.5, ls=":"); ax.axhline(1 / 3, color="k", lw=0.5, ls=":")
        ax.set(xlim=(0, 4), ylim=(0.2, 1.02), xlabel="step size relative to the published threshold", ylabel="proportion correct")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        fig.tight_layout(); fig.savefig(a.out)
        print(f"\nwrote {a.out}")
    return mine, scales


if __name__ == "__main__":
    main()
