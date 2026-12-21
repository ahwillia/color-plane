"""Reads the session files the web app downloads (JSON lines: a header, then one record per trial)."""
from __future__ import annotations

import json

import numpy as np


def load(paths, condition=None):
    """(ref, comparison, correct, meta) in the paper's W coordinates, pooled over session files. Practice and
    catch trials are left out. All files must be from one stimulus version and condition (or give `condition`)."""
    ref, comp, y, seen, n_files = [], [], [], set(), 0
    for path in paths:
        records = [json.loads(line) for line in open(path) if line.strip()]
        head = next(r for r in records if r.get("type") == "session")
        info = head["stimulus"].get("info") or {}
        if head["stimulus"].get("name") != "color-plane":
            raise ValueError(f"{path} is not a color-plane session")
        if condition is not None and head.get("condition") != condition:
            continue
        seen.add((head["stimulus"]["version"], head.get("condition")))
        n_files += 1
        for r in records:
            if r.get("type") != "trial" or r.get("practice") or r.get("is_catch"):
                continue
            ref.append(np.array(r["ref_xy"]) * info["w_range"])
            comp.append(np.array(r["probe_xy"]) * info["w_range"])
            y.append(int(bool(r["correct"])))
    if len(seen) > 1:
        raise ValueError(f"sessions from different versions or conditions: {sorted(seen)}; pass condition=")
    return np.array(ref).reshape(-1, 2), np.array(comp).reshape(-1, 2), np.array(y), dict(files=n_files, kinds=sorted(seen))
