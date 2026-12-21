"""Renders the three rooms (render/scene.py) and writes blob_data.js, the per-pixel maps stimulus.js builds its
images from.

    python render/bake.py render/cache/blob_mesh.npz

For each position k (0 top, 1 bottom left, 2 bottom right) and each of the SIZE x SIZE image pixels:
  cover   share of the pixel that shows the blob
  shade   light reflected by the blob there, relative to its average over the central disc (below)
  room    light reflected by the cube there, relative to the cube's back wall
so that   pixel = cover * shade * colour + (1 - cover) * room * room colour.

The central disc is where the paper measured the blob's light when calibrating (its Appendix 11, figure 1A): a
disc about 0.27 of the room's width across at the blob's centre. A colour's nominal value is therefore the light
from that disc, as in the paper.
"""
from __future__ import annotations

import base64
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene                    # noqa: E402

SIZE, SUB = 128, 4
SPOT = 0.27                     # the measured disc's diameter, as a share of the room's width
SCALE = 32768                   # shade and room are stored as round(value * SCALE) in 16 bits (values up to 2)


def bake(mesh):
    d = np.load(mesh)
    v, n, t = d["v"].astype(float), d["n"].astype(float), d["t"]
    out = []
    for k in range(3):
        blob, shade, ids = scene.render_room(v, n, t, k, SIZE * SUB)
        assert (ids >= 0).all()
        yy, xx = np.mgrid[:SIZE * SUB, :SIZE * SUB]
        cy, cx = [c.mean() for c in np.nonzero(blob)]                          # the blob's centre in the image
        spot = blob & (np.hypot(yy - cy, xx - cx) < SPOT * SIZE * SUB / 2)
        back = ids == 0
        back_wall = back & (np.abs(shade - np.median(shade[back])) < 1e-9 + 0.02)   # the cube's commonest value: its back wall
        b = blob.reshape(SIZE, SUB, SIZE, SUB)
        s = shade.reshape(SIZE, SUB, SIZE, SUB)
        cover = b.mean((1, 3))
        with np.errstate(invalid="ignore", divide="ignore"):
            sh = np.where(cover > 0, (s * b).sum((1, 3)) / b.sum((1, 3)), 0) / shade[spot].mean()
            rm = np.where(cover < 1, (s * ~b).sum((1, 3)) / (~b).sum((1, 3)), 0) / np.median(shade[back_wall])
        out.append((cover, sh, rm))
        print(f"position {k}: blob covers {cover.mean():.3f} of the image; shade {sh[cover == 1].min():.3f} to {sh.max():.3f} "
              f"(disc = 1); cube {rm[cover == 0].min():.3f} to {rm.max():.3f} (back wall = 1)")
    return out


def write(out, path):
    enc = lambda a, dtype: base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()
    lines = ["// Written by render/bake.py: the paper's blob in its room, seen at the three positions. Do not edit by hand.",
             f"window.BLOB_DATA = {{ size: {SIZE}, scale: {SCALE}, positions: ["]
    for cover, sh, rm in out:
        assert sh.max() * SCALE < 65535 and rm.max() * SCALE < 65535
        lines.append("  { cover: \"" + enc(np.round(cover * 255), np.uint8) + "\",")
        lines.append("    shade: \"" + enc(np.round(sh * SCALE), "<u2") + "\",")
        lines.append("    room: \"" + enc(np.round(rm * SCALE), "<u2") + "\" },")
    lines.append("] };")
    open(path, "w").write("\n".join(lines) + "\n")
    print("wrote", path, os.path.getsize(path) // 1024, "kB")


if __name__ == "__main__":
    write(bake(sys.argv[1]), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blob_data.js"))
