"""The paper's scene, rebuilt from its published Unity scene file and Blender object, and a small renderer for it.

Unity coordinates (x right, y up, z away from the camera). The camera is at the origin looking along +z. Each of
the three rooms is centred 15 units away; inside it are an open-fronted cube, the blob, and a light on the room's
axis 3.6 units in front of its centre. The lights cast no shadows and have no distance fall-off within the scene.

Numbers are from Expt_color_discrimination.unity (https://osf.io/k27js, "Unity game objects"):
  rooms       position (0, 1.275, 15), (-1.275, -1.275, 15), (1.275, -1.275, 15); scale 0.8; turned 90 deg about y
  cube        scale 1.3374 in the room (so half-size 1.07 here, taking the cube mesh to be 2 units wide)
  blob        position (-0.01, -0.05, 0.04) in the room, scale 0.8, turned -90 deg about x (the usual Blender import)
  light       spot, 179 deg, intensity 1, at (4.5, 0, 0) in the room, i.e. 3.6 units towards the camera
  camera      perspective, 26.99 deg vertical field of view
Not in the published files, so chosen here to resemble the paper's figures: the cube's wall thickness, the share of
ambient light, and a matte (Lambertian) surface as the paper describes.
"""
from __future__ import annotations

import numpy as np

ROOMS = np.array([[0.0, 1.275, 15.0], [-1.275, -1.275, 15.0], [1.275, -1.275, 15.0]])    # top, bottom left, bottom right
HALF = 0.8 * 1.3374 * 1.0            # the cube's half-size
WALL = 0.04 * HALF                   # wall thickness (chosen)
LIGHT_Z = -0.8 * 4.5                 # the light, relative to the room's centre
BLOB_SCALE, BLOB_AT = 0.8 * 0.8, 0.8 * np.array([0.04, -0.05, 0.01])    # (-0.01, -0.05, 0.04) after the room's turn
# Ambient light as a share of the light's full strength (chosen): on the blob, and on the cube, whose side walls
# are only about a third darker than its back wall in the paper's figures.
AMBIENT, AMBIENT_CUBE = 0.30, 1.0


def blob_world(v, n, centre):
    """Blender mesh coordinates -> Unity world. Unity's importer mirrors x; the blob is turned -90 deg about x and
    the room 90 deg about y: (bx, by, bz) -> (-by, bz, bx). So Blender's z is up and the camera sees the -x side."""
    M = np.array([[0, -1, 0], [0, 0, 1], [1, 0, 0]], float)
    return centre + BLOB_AT + BLOB_SCALE * v @ M.T, n @ M.T


def room_quads():
    """The open-fronted cube around the origin: quads (4 corners each) with their outward-facing normals as seen
    from inside or in front: the front rim, the four inner walls and the inner back wall."""
    h, t = HALF, WALL
    i = h - t
    zf, zb = -h, h - t                                                   # front opening and inner back wall
    q = []
    q.append(([[-i, -i, zb], [i, -i, zb], [i, i, zb], [-i, i, zb]], [0, 0, -1]))            # back wall
    q.append(([[-i, -i, zf], [-i, -i, zb], [-i, i, zb], [-i, i, zf]], [1, 0, 0]))           # left wall
    q.append(([[i, -i, zf], [i, i, zf], [i, i, zb], [i, -i, zb]], [-1, 0, 0]))              # right wall
    q.append(([[-i, -i, zf], [i, -i, zf], [i, -i, zb], [-i, -i, zb]], [0, 1, 0]))           # floor
    q.append(([[-i, i, zf], [-i, i, zb], [i, i, zb], [i, i, zf]], [0, -1, 0]))              # ceiling
    for a, b in (((-h, -h), (h, -i)), ((-h, i), (h, h)), ((-h, -i), (-i, i)), ((i, -i), (h, i))):   # the rim, 4 strips
        q.append(([[a[0], a[1], zf], [b[0], a[1], zf], [b[0], b[1], zf], [a[0], b[1], zf]], [0, 0, -1]))
    return q


def rasterise(tris, normals, ids, centre_uv, half_uv, size):
    """Perspective z-buffer. tris (m, 3, 3) world triangles, normals (m, 3, 3) per corner, ids (m,) object label.
    The image covers u = x/z, v = y/z within half_uv of centre_uv. Returns per pixel: id (-1 = nothing), the
    surface point and its normal."""
    zbuf = np.full((size, size), np.inf)
    out_id = np.full((size, size), -1)
    P, Nn = np.zeros((size, size, 3)), np.zeros((size, size, 3))
    uv = tris[:, :, :2] / tris[:, :, 2:3]
    px = (uv[:, :, 0] - centre_uv[0] + half_uv) / (2 * half_uv) * size - 0.5
    py = (centre_uv[1] + half_uv - uv[:, :, 1]) / (2 * half_uv) * size - 0.5
    lo_x, hi_x = np.floor(px.min(1)).astype(int), np.ceil(px.max(1)).astype(int)
    lo_y, hi_y = np.floor(py.min(1)).astype(int), np.ceil(py.max(1)).astype(int)
    keep = (hi_x >= 0) & (lo_x < size) & (hi_y >= 0) & (lo_y < size)
    for k in np.nonzero(keep)[0]:
        x0, x1, y0, y1 = max(lo_x[k], 0), min(hi_x[k], size - 1), max(lo_y[k], 0), min(hi_y[k], size - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        ax, ay, bx, by, cx, cy = px[k, 0], py[k, 0], px[k, 1], py[k, 1], px[k, 2], py[k, 2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        if not inside.any():
            continue
        # perspective-correct interpolation
        iz = w0 / tris[k, 0, 2] + w1 / tris[k, 1, 2] + w2 / tris[k, 2, 2]
        z = 1 / iz
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        hit = inside & (z < sub)
        if not hit.any():
            continue
        b = np.stack([w0 / tris[k, 0, 2], w1 / tris[k, 1, 2], w2 / tris[k, 2, 2]], -1) * z[..., None]
        sub[hit] = z[hit]
        out_id[y0:y1 + 1, x0:x1 + 1][hit] = ids[k]
        P[y0:y1 + 1, x0:x1 + 1][hit] = (b @ tris[k])[hit]
        Nn[y0:y1 + 1, x0:x1 + 1][hit] = (b @ normals[k])[hit]
    return out_id, P, Nn


def render_room(v, n, t, k, size, ambient=AMBIENT, ambient_cube=AMBIENT_CUBE):
    """Room k (0 top, 1 bottom left, 2 bottom right) at size x size samples. Returns (blob, shade): blob is True
    where the blob is seen; shade is the light reflected by a white matte surface there (blob or cube), as a share
    of the light's full strength: (ambient + cos of the angle to the light) / (1 + ambient), with the blob's or the
    cube's ambient share."""
    centre = ROOMS[k]
    bv, bn = blob_world(v, n, centre)
    tris, norms, ids = [bv[t]], [bn[t]], [np.ones(len(t), int)]
    for corners, normal in room_quads():
        c = np.array(corners, float) + centre
        tris.append(np.array([[c[0], c[1], c[2]], [c[0], c[2], c[3]]]))
        norms.append(np.tile(np.array(normal, float), (2, 3, 1)))
        ids.append(np.zeros(2, int))
    tris, norms, ids = np.concatenate(tris), np.concatenate(norms), np.concatenate(ids)
    # the image is the cube's front face: its edges are the image's edges
    zf = centre[2] - HALF
    out_id, P, Nn = rasterise(tris, norms, ids, centre[:2] / zf, HALF / zf, size)
    light = centre + np.array([0, 0, LIGHT_Z])
    L = light - P
    L /= np.maximum(np.linalg.norm(L, axis=-1, keepdims=True), 1e-12)
    Nn = Nn / np.maximum(np.linalg.norm(Nn, axis=-1, keepdims=True), 1e-12)
    a = np.where(out_id == 1, ambient, ambient_cube)
    shade = (a + np.clip((Nn * L).sum(-1), 0, None)) / (1 + a)
    shade[out_id < 0] = 0
    return out_id == 1, shade, out_id
