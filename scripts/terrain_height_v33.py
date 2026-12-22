"""Terrain height of Tamriel from the LAND records of Skyrim.esm (VHGT), for placing the v33 posts.

    python scripts/terrain_height_v33.py X Y [X Y ...]
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
from parser_esm import Plugin

ESM = str(Path(json.loads((ROOT / 'config.json').read_text('utf-8'))['runtime']) / 'Data/Skyrim.esm')
_cache = {}


def _walk(p, ini, fin, ctx):
    d, pos = p.d, ini
    while pos + 24 <= fin:
        t = d[pos:pos + 4]
        tam, = struct.unpack_from('<I', d, pos + 4)
        if t == b'GRUP':
            label, = struct.unpack_from('<I', d, pos + 8)
            gt, = struct.unpack_from('<I', d, pos + 12)
            c = dict(ctx)
            if gt == 1:
                c['ws'] = label
            if gt in (6, 8, 9, 10):
                c['cell'] = label
            if gt == 1 and label != 0x3C:
                pos += tam
                continue
            yield from _walk(p, pos + 24, pos + tam, c)
            pos += tam
            continue
        yield t, pos, ctx
        pos += 24 + tam


def load(wanted):
    """{(cx, cy): (offset, 33x33 heights)} for the exterior cells in `wanted`."""
    p = Plugin(ESM)
    cellxy, lands = {}, {}
    for t, off, ctx in _walk(p, p.inicio_datos, len(p.d), {}):
        if ctx.get('ws') != 0x3C:
            continue
        if t == b'CELL':
            s = dict(p.subrecords(p.datos(off)))
            if 'XCLC' in s:
                cellxy[p.form_id(off)] = struct.unpack_from('<ii', s['XCLC'])
        elif t == b'LAND':
            lands[ctx.get('cell')] = off
    out = {}
    for cell, off in lands.items():
        xy = cellxy.get(cell)
        if xy and xy in wanted:
            s = dict(p.subrecords(p.datos(off)))
            if 'VHGT' not in s:
                continue
            base, = struct.unpack_from('<f', s['VHGT'], 0)
            g = struct.unpack_from('<1089b', s['VHGT'], 4)
            h = [[0.0] * 33 for _ in range(33)]
            col0 = base
            for r in range(33):
                col0 += g[r * 33]
                v = col0
                for c in range(33):
                    if c:
                        v += g[r * 33 + c]
                    h[r][c] = v * 8.0
            out[xy] = h
    return out


def height(points):
    cells = {(int(x // 4096), int(y // 4096)) for x, y in points}
    cells |= {(c[0] + dx, c[1] + dy) for c in list(cells) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    H = load(cells)
    res = []
    for x, y in points:
        cx, cy = int(x // 4096), int(y // 4096)
        h = H.get((cx, cy))
        if h is None:
            res.append(None)
            continue
        fx, fy = (x - cx * 4096) / 128.0, (y - cy * 4096) / 128.0
        c0, r0 = min(int(fx), 31), min(int(fy), 31)
        tx, ty = fx - c0, fy - r0
        z = (h[r0][c0] * (1 - tx) * (1 - ty) + h[r0][c0 + 1] * tx * (1 - ty) + h[r0 + 1][c0] * (1 - tx) * ty + h[r0 + 1][c0 + 1] * tx * ty)
        res.append(z)
    return res


if __name__ == '__main__':
    a = [float(v) for v in sys.argv[1:]]
    pts = list(zip(a[0::2], a[1::2]))
    for (x, y), z in zip(pts, height(pts)):
        print('%.0f %.0f -> z %s' % (x, y, 'n/a' if z is None else '%.0f' % z))
