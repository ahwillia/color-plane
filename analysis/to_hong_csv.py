"""Writes this app's sessions in the trial format of the paper's published data, so that code written for the
published files (for example psyphy's hong2025 loader and its fitting example) reads them unchanged.

    python analysis/to_hong_csv.py data/*.jsonl --out trial_data_web.csv

Columns: TrialType ("AEPsych_<n>_staircase_<n>": this app's adaptive trials stand in for the paper's AEPsych
trials), xref and x1 (reference and comparison in W coordinates, "w1,w2"), y (1 = correct).
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sessions                # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--condition", default=None)
    ap.add_argument("--out", default="trial_data_web.csv")
    a = ap.parse_args(argv)
    ref, comp, y, meta = sessions.load(a.files, a.condition)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["TrialType", "xref", "x1", "y"])
        for i, (r, c, yi) in enumerate(zip(ref, comp, y)):
            w.writerow([f"AEPsych_{i}_staircase_{i}", f"{r[0]:.8f},{r[1]:.8f}", f"{c[0]:.8f},{c[1]:.8f}", int(yi)])
    print(f"wrote {len(y)} trials from {meta['files']} file(s) to {a.out}")


if __name__ == "__main__":
    main()
