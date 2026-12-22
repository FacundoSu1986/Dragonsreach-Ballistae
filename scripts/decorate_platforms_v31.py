"""v31: Whiterun shields and banners on the bastions (nifly, no Blender).

The bastion meshes come out of build_platforms_v31.py as own geometry. This second pass copies a few vanilla
Whiterun props INTO the same NIF as static shapes, the way build_operador_malla.py does for the guard:

  * round shields (WRIntShield01..07: painted Nord shields, the ones hanging in Whiterun's interiors), a row
    on the outer face of the side rails and on the inner face of the rear rails, scaled to 0.54;
  * the Whiterun horse banner (CityBannerWhiterun01Inside, skinned and animated in the vanilla file; here
    frozen in its rest pose) hanging from the bars of the four finials, scaled to 0.8.

All of one material goes into one shape (3 draw calls for 15+ props). Shader recipes are the vanilla ones with
the flags a static, unskinned mesh can carry (build_operador_malla.copiar_shader), so Community Shaders' PBR
path never meets a skinned-flag mismatch. Textures stay vanilla references; nothing is shipped.

    python scripts/decorate_platforms_v31.py <voladizo.nif> <este|oeste> [--out file] [--extraido DIR]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import build_operador_malla as BO      # M(), copiar_shader(), ADDON, EXTRAIDO

SHIELD_REL = 'architecture/whiterun/wrclutter/wrintshield%02d.nif'
BANNER_REL = 'architecture/whiterun/wrclutter/citybannerwhiterun01inside.nif'


def _world(nif, name, cache):
    if name in cache:
        return cache[name]
    node = nif.nodes[name]
    loc = BO.M(node.transform)
    p = node.parent
    w = (_world(nif, p.name, cache) @ loc) if (p is not None and p.name in nif.nodes) else loc
    cache[name] = w
    return w


def static_geometry(nif, shape):
    """(verts, normals|None, uvs, tris, colors|None) of a vanilla shape in the NIF's root frame (rest pose if skinned)."""
    v = np.array(shape.verts, float)
    n = np.array(shape.normals, float) if shape.normals else None
    if n is not None and len(n) != len(v):
        n = None
    if shape.has_skin_instance:
        cache = {}
        acc = np.zeros_like(v)
        nacc = np.zeros_like(v)
        wsum = np.zeros(len(v))
        for bn in shape.bone_names:
            T = _world(nif, bn, cache) @ BO.M(shape.get_shape_skin_to_bone(bn))
            for vi, w in shape.bone_weights.get(bn, []):
                acc[vi] += w * (T[:3, :3] @ v[vi] + T[:3, 3])
                if n is not None:
                    nacc[vi] += w * (T[:3, :3] @ n[vi])
                wsum[vi] += w
        wsum[wsum == 0] = 1
        p = acc / wsum[:, None]
        if n is not None:
            n = nacc / wsum[:, None]
    else:
        G = BO.M(shape.global_transform)
        p = (G[:3, :3] @ v.T).T + G[:3, 3]
        if n is not None:
            n = (G[:3, :3] @ n.T).T
    if n is not None:
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    tris = [tuple(int(i) for i in t) for t in shape.tris]
    uvs = [tuple(u) for u in shape.uvs]
    return p, n, uvs, tris


def rz(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Bucket:
    """All instances of one vanilla shape (same texture / shader) merged into one new shape."""

    def __init__(self, template):
        self.template = template          # a vanilla NiShape: shader recipe donor
        self.verts, self.norms, self.uvs, self.tris = [], [], [], []

    def add(self, p, n, uvs, tris, R, scale, pos):
        q = (R @ (p * scale).T).T + np.asarray(pos)
        base = len(self.verts)
        self.verts += [tuple(map(float, x)) for x in q]
        if n is not None:
            nn = (R @ n.T).T
            self.norms += [tuple(map(float, x)) for x in nn]
        self.uvs += uvs
        self.tris += [(a + base, b + base, c + base) for a, b, c in tris]


def decorate(src, side, out, extraido=BO.EXTRAIDO, addon=BO.ADDON, decor=None):
    sys.path.insert(0, str(addon))
    from pyn.pynifly import NifFile
    import platforms_v31_geometry as G

    if decor is None:
        cfg = json.loads((ROOT / 'config.json').read_text())
        decor = G.build(side, cfg)[3]
    base = Path(extraido) / 'meshes'
    nif = NifFile(str(src))
    nif.filepath = str(out)
    parent = nif.nodes['AstraVoladizo_' + side]
    cache = {}

    def open_vanilla(rel):
        if rel not in cache:
            cache[rel] = NifFile(str(base / rel.replace('/', '\\')))
        return cache[rel]

    buckets = {}
    counts = {'shield': 0, 'banner': 0}
    for d in decor:
        R = rz(d['yaw'])
        if d['kind'] == 'shield':
            vn = open_vanilla(SHIELD_REL % d['variant'])
            for k, shape in enumerate(vn.shapes):
                key = ('shield', k, SHIELD_REL % d['variant'] if False else None)
                tex = shape.textures.get('Diffuse', '').lower()
                key = ('shield', tex)
                if key not in buckets:
                    buckets[key] = Bucket(shape)
                p, n, uvs, tris = static_geometry(vn, shape)
                buckets[key].add(p, n, uvs, tris, R, d['scale'], d['pos'])
            counts['shield'] += 1
        elif d['kind'] == 'prop':
            vn = open_vanilla(d['rel'])
            for shape in vn.shapes:
                tex = shape.textures.get('Diffuse', '').lower()
                key = ('prop', tex)
                if key not in buckets:
                    buckets[key] = Bucket(shape)
                p, n, uvs, tris = static_geometry(vn, shape)
                buckets[key].add(p, n, uvs, tris, R, d['scale'], d['pos'])
            counts['prop'] = counts.get('prop', 0) + 1
        elif d['kind'] == 'banner':
            vn = open_vanilla(BANNER_REL)
            shape = vn.shapes[0]
            key = ('banner', shape.textures.get('Diffuse', '').lower())
            if key not in buckets:
                buckets[key] = Bucket(shape)
            p, n, uvs, tris = static_geometry(vn, shape)
            buckets[key].add(p, n, uvs, tris, R, d['scale'], d['pos'])
            counts['banner'] += 1
    names = {'shield': 'Decor_Escudos', 'banner': 'Decor_Estandartes', 'prop': 'Decor_Utiles'}
    created = []
    for (kind, tex), b in buckets.items():
        label = Path(tex.replace('\\', '/')).stem
        name = '%s_%s' % (names[kind], label)
        norm = b.norms if len(b.norms) == len(b.verts) else None
        sh = nif.createShapeFromData(name, b.verts, b.tris, b.uvs, norm, parent=parent)
        BO.copiar_shader(b.template, sh, None, None)
        created.append((name, len(b.verts), len(b.tris)))
    nif.save()
    return counts, created


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('side', choices=('este', 'oeste'))
    ap.add_argument('--out')
    ap.add_argument('--extraido', default=str(BO.EXTRAIDO))
    a = ap.parse_args()
    out = a.out or a.src
    counts, created = decorate(a.src, a.side, out, a.extraido)
    print('decor:', counts)
    for c in created:
        print('  shape', c)
