"""Meshes for the Whiterun Has Walls patch: the gate platform and the west bastion with their lower braces and posts
lengthened towards the wall.

    python scripts/build_whw_meshes.py

The patch moves these posts straight out from the WHW walls (build_whw_patch.py). Their decks then clear the new stone
faces, but the feet of the braces and posts under the deck, which rested on the vanilla wall, end in the air (in-game
report 2026-10-21). Here every vertex under the deck moves back towards the wall (+y, the rear of the platform) by up
to the same distance the patch moved the post out, so the feet land where they stood before:

    dy = EXT * t_y * t_z
    t_y = 0 at REAR_ZONE units in front of the rearmost under-deck vertex, 1 at it (only the rear of the braces bends)
    t_z = 0 at the deck underside (z >= Z_TOP), 1 from Z_FULL down (the deck, rails and gun seat do not change)

The vertex positions are float32 in the BSTriShape vertex blocks; each block is located from the shape's own vertex
list and rewritten in place (same size, same topology). Collision is not touched: it is the walkable deck.

Gate only: the six diagonal braces under the deck (the V pairs left, centre, right, with their end caps) are removed,
their vertices collapsed to one point so their triangles have no area (in-game reports 2026-10-21: removing only the
rear three left the front three floating in front of the WHW gatehouse face).
"""
import shutil
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import build_operador_malla as BO  # noqa: E402
sys.path.insert(0, str(BO.ADDON))
from pyn.pynifly import NifFile  # noqa: E402

OUT = ROOT / 'addons/WHWPatch/meshes/AstraAsedio/WHW'
Z_TOP, Z_FULL, REAR_ZONE = -30.0, -70.0, 150.0
JOBS = {   # source mesh, extension (= the patch's outward move of that post)
    'voladizo_oeste.nif': (ROOT / 'addons/WhiterunTorres/meshes/AstraAsedio/voladizo_oeste.nif', 80.0),
    'puesto_puerta.nif': (ROOT / 'addons/Puestos/meshes/AstraAsedio/puesto_puerta.nif', 130.0),
}


def find_block(raw, verts, start):
    """Offset and stride of the vertex block holding `verts` (float32 xyz at the head of each vertex record)."""
    first = struct.pack('<3f', *verts[0])
    pos = raw.find(first, start)
    while pos >= 0:
        nxt = raw.find(struct.pack('<3f', *verts[1]), pos + 12, pos + 12 + 64)
        if nxt > 0:
            stride = nxt - pos
            if all(raw[pos + i * stride:pos + i * stride + 12] == struct.pack('<3f', *verts[i]) for i in range(len(verts))):
                return pos, stride
        pos = raw.find(first, pos + 1)
    raise RuntimeError('vertex block not found')


REMOVE = {'puesto_puerta.nif': lambda w: w[:, 2].min() < -140}   # all six under-deck braces + their caps


def components(tris, n):
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in tris:
        for x, y in ((a, b), (b, c)):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[rx] = ry
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def bend(v, ext, rear):
    t_y = np.clip((v[:, 1] - (rear - REAR_ZONE)) / REAR_ZONE, 0, 1)
    t_z = np.clip((Z_TOP - v[:, 2]) / (Z_TOP - Z_FULL), 0, 1)
    out = v.copy()
    out[:, 1] += ext * t_y * t_z
    return out


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    removed = {}
    for name, (src, ext) in JOBS.items():
        nif = NifFile(str(src))
        shapes = [s for s in nif.shapes if 'stockade' in s.name]
        for s in shapes:
            assert np.allclose(BO.M(s.global_transform), np.eye(4)), 'shape not in platform space: ' + s.name
        low = np.vstack([np.array(s.verts, np.float32) for s in shapes])
        rear = float(low[low[:, 2] < Z_FULL][:, 1].max())
        raw = bytearray(src.read_bytes())
        cursor = 0
        moved = 0
        for s in shapes:
            v = np.array(s.verts, np.float32)
            pos, stride = find_block(bytes(raw), v, cursor)
            nv = bend(v.astype(np.float64), ext, rear).astype(np.float32)
            if name in REMOVE:
                for ids in components(np.array(s.tris), len(v)):
                    if REMOVE[name](v[ids]):
                        nv[ids] = nv[ids[0]]
                        removed[name] = removed.get(name, 0) + 1
            for i in range(len(v)):
                raw[pos + i * stride:pos + i * stride + 12] = struct.pack('<3f', *nv[i])
            moved += int((np.abs(nv - v) > 1e-3).any(axis=1).sum())
            cursor = pos + stride * len(v)
        dst = OUT / name
        dst.write_bytes(bytes(raw))
        # read back: same shapes, same counts, the bend is what was asked and nothing above the deck moved
        back = NifFile(str(dst))
        for s, b in zip(shapes, [x for x in back.shapes if 'stockade' in x.name]):
            v = np.array(s.verts, float)
            w = np.array(b.verts, float)
            keep = np.ones(len(v), bool)
            if name in REMOVE:
                for ids in components(np.array(s.tris), len(v)):
                    if REMOVE[name](v[ids]):
                        keep[ids] = False
                        assert np.allclose(w[ids], w[ids[0]]), 'removed part not collapsed: ' + s.name
            assert len(v) == len(w) and np.allclose(w[keep], bend(v, ext, rear)[keep], atol=1e-3), s.name
            top = keep & (v[:, 2] >= Z_TOP)
            assert np.allclose(w[top], v[top]), 'deck moved: ' + s.name
        report[name] = {'extension': ext, 'rear_y': round(rear, 1), 'vertices_moved': moved, 'parts_removed': removed.get(name, 0)}
        print(name, report[name])
    return report


if __name__ == '__main__':
    build()
