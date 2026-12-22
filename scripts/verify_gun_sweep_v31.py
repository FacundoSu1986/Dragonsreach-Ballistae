"""v31: does the TURNING gun (barrel, bow, turntable, guard, support, links) clear the new bastions?

verify_firing_envelope_v31.py proves the bore line and the bolt are free. This one sweeps the whole rotating
assembly of ballesta_guardia.nif through the firing sector and tests every vertex against the platform's
solids (rails, posts, finials, braziers, barrels, wings): the guard now turns with the gun, so everything
within ~190 u of the yaw axis has to stay clear of the rails at every yaw.

Frames (NIF root = gun root, placed at site['gun_local_pos'] on the platform):
  CTRL_GIRO_360   yaw  about +Z through (0, 0, 99.5)          children: ELEVACION, OPERADOR_SOPORTE, guide posts, turntable
  CTRL_ELEVACION  pitch about +X through (0, 0, 117), the DLL writes rx(-pitch)   children: barrel, bow, arms, ropes, hanger
  OPERADOR_SOPORTE (v32) the basket: rises and falls with the pitch (build_operador_malla.colgado), never rotates;
                  its chains run from the basket's eyes to the hanger's eyes (GuardRuntime.cpp hangBasket)

Two tolerances, one per group of moving parts:
  * the turning-only group (guard, support, turntable, links) ignores the first `SHRINK` units of every solid:
    the guard's boots sink ~2 u into the plate that stands on the deck, which nobody can see;
  * the elevating group (barrel, bow, arms, ropes, bolt) must stay `CLEARANCE` units OUTSIDE every solid:
    the rim beams stand 1.5 u proud of the deck but are not collision solids, and a barrel that skims a
    rim looks wrong.

    python scripts/verify_gun_sweep_v31.py [--json]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import platforms_v31_geometry as G
import verify_firing_envelope_v31 as E
import build_operador_malla as BO

GUN_NIF = ROOT / 'mod/meshes/AstraAsedio/ballesta_guardia.nif'
YAW_NODE, PITCH_NODE, BASKET_NODE = 'CTRL_GIRO_360', 'CTRL_ELEVACION', 'OPERADOR_SOPORTE'
SHRINK = 3.0
CLEARANCE = 2.5
YAW_STEP, PITCH_STEP = 5, 5


def sample(lo, hi, step):
    """Aim samples from lo to hi: every multiple of `step` from 0, plus both ends."""
    return sorted(set(range(0, hi + 1, step)) | set(range(0, lo - 1, -step)) | {lo, hi})


def _world(nif, node, cache):
    if node.name in cache:
        return cache[node.name]
    loc = BO.M(node.transform)
    p = node.parent
    w = (_world(nif, p, cache) @ loc) if (p is not None and p.name in nif.nodes) else loc
    cache[node.name] = w
    return w


GROUPS = ('yaw', 'pitch', 'basket', 'chain')


def moving_vertices(nif_path=GUN_NIF, addon=BO.ADDON):
    """clouds {'yaw': turn only, 'pitch': turn and elevate, 'basket': turn and rise with the pitch, 'chain': chain
    vertices in their own node frame (+Z from the basket eye to the hanger eye, x of the side added by pose_groups)},
    names (same keys, one shape name per vertex), pivots."""
    sys.path.insert(0, str(addon))
    from pyn.pynifly import NifFile
    nif = NifFile(str(nif_path))
    cache = {}
    names = {k: [] for k in GROUPS}
    clouds = {k: [] for k in GROUPS}
    for shape in nif.shapes:
        chain = []
        parent = shape.parent
        while parent is not None:
            chain.append(parent.name)
            parent = parent.parent
        if YAW_NODE not in chain:
            continue                                   # base / pedestal: does not move
        v = np.array(shape.verts, float)
        if shape.name.startswith('CadenaForma_'):
            S = BO.M(shape.transform)
            clouds['chain'].append((S[:3, :3] @ v.T).T + S[:3, 3])
            names['chain'] += [shape.name] * len(v)
            continue
        group = 'pitch' if PITCH_NODE in chain else 'basket' if BASKET_NODE in chain else 'yaw'
        W = _world(nif, shape.parent, cache) @ BO.M(shape.transform)
        clouds[group].append((W[:3, :3] @ v.T).T + W[:3, 3])
        names[group] += [shape.name] * len(v)
    pivots = {'yaw': _world(nif, nif.nodes[YAW_NODE], cache)[:3, 3], 'pitch': _world(nif, nif.nodes[PITCH_NODE], cache)[:3, 3]}
    return {k: (np.vstack(c) if c else np.zeros((0, 3))) for k, c in clouds.items()}, names, pivots


def turn_names(names):
    """Shape name of every vertex of the first array pose_groups returns."""
    return names['yaw'] + names['basket'] + names['chain']


def chain_cloud(clouds, names, pitch_deg):
    """Chain vertices placed like GuardRuntime.cpp hangBasket does at this pitch (gun-root coordinates, yaw 0)."""
    if not len(clouds['chain']):
        return np.zeros((0, 3))
    dz, A, B = BO.colgado(pitch_deg)
    side = np.array([1.0 if n.endswith('_I') else -1.0 for n in names['chain']])
    out = np.empty_like(clouds['chain'])
    for sx in (1.0, -1.0):
        m = side == sx
        a = np.array([sx * A[0], A[1], A[2]])
        b = np.array([sx * B[0], B[1], B[2]])
        out[m] = (BO.rot_from_z(a - b) @ clouds['chain'][m].T).T + b
    return out


def pose_groups(clouds, pivots, yaw_deg, pitch_deg, names=None):
    """(turning vertices: turn-only + basket + chains, elevating vertices) for one aim, in gun-root coordinates.
    `names` (from moving_vertices) is needed to place the chains; without it they are left out."""
    cp, sp = math.cos(math.radians(pitch_deg)), math.sin(math.radians(pitch_deg))
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    # rx(-pitch): y' = cp*y + sp*z ; z' = -sp*y + cp*z   (same convention as verify_firing_envelope_v31.rot)
    Rx = np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]])
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    pp, yp = pivots['pitch'], pivots['yaw']
    pitch_cloud = (Rx @ (clouds['pitch'] - pp).T).T + pp
    basket = clouds['basket'] + np.array([0.0, 0.0, BO.colgado(pitch_deg)[0]]) if len(clouds['basket']) else np.zeros((0, 3))
    chains = chain_cloud(clouds, names, pitch_deg) if names is not None else np.zeros((0, 3))
    turn = lambda P: (Rz @ (P - yp).T).T + yp
    return turn(np.vstack([clouds['yaw'], basket, chains])), turn(pitch_cloud)


def pose(clouds, pivots, yaw_deg, pitch_deg, names=None):
    """All moving vertices for one aim, in gun-root coordinates."""
    return np.vstack(pose_groups(clouds, pivots, yaw_deg, pitch_deg, names))


def solid_mask(solid, P, shrink=SHRINK):
    t = solid['t']
    if t == 'box':
        lo = np.array(solid['lo'], float) + shrink
        hi = np.array(solid['hi'], float) - shrink
        return np.all((P >= lo) & (P <= hi), axis=1)
    if t == 'obb':
        c = np.array(solid['c'], float)
        axes = np.array(solid['ax'], float)
        h = np.array(solid['h'], float) - shrink
        return np.all(np.abs((P - c) @ axes.T) <= h, axis=1)
    if t == 'prism':
        poly = [tuple(p) for p in solid['poly']]
        if poly[0] == poly[-1]:
            poly = poly[:-1]
        pts = np.array(poly, float)
        area = 0.5 * np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
        s = 1.0 if area > 0 else -1.0
        ok = (P[:, 2] >= solid['z0'] + shrink) & (P[:, 2] <= solid['z1'] - shrink)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            e = b - a
            n = math.hypot(e[0], e[1]) or 1.0
            inward = s * (e[0] * (P[:, 1] - a[1]) - e[1] * (P[:, 0] - a[0])) / n
            ok &= inward >= shrink
        return ok
    raise ValueError(t)


def decor_solids(decor):
    """Shields and banners have no collision in the NIF, but the turning gun must not pass through them either:
    stand-in boxes (shield: disc d=56 x 12 thick, facing out; banner: 70 x 8 x 118 hanging from the bar)."""
    out = []
    for d in decor:
        x, y, z = d['pos']
        if d['kind'] == 'shield':
            r = d['scale'] * 103.0 / 2.0
            horizontal = abs(math.sin(math.radians(d['yaw']))) > 0.5      # yaw 90: the shield faces along y
            half = (r, 6.0, r) if horizontal else (6.0, r, r)
            out.append({'t': 'box', 'lo': (x - half[0], y - half[1], z - half[2]), 'hi': (x + half[0], y + half[1], z + half[2])})
        elif d['kind'] == 'banner':
            out.append({'t': 'box', 'lo': (x - 35, y - 4, z - 118), 'hi': (x + 35, y + 4, z)})
    return out


def check(name, cfg, yaw_step=YAW_STEP, pitch_step=PITCH_STEP, with_decor=True, extra=(), clearance=None,
          turn_clearance=None, build=None):
    """`build`: geometry module's build() (default the v31 bastions; v33 passes platforms_v33_geometry.build).
    `extra`: more obstacles in platform-local units (tests use it to prove the check can fail).
    `clearance`: how far OUTSIDE every solid the elevating group must stay (default CLEARANCE).
    `turn_clearance`: the same for the turning-only group (guard, dais, links), against everything that is not a
    deck slab (the dais stands ON the deck, so slabs keep the SHRINK tolerance)."""
    clearance = CLEARANCE if clearance is None else clearance
    site, parts, solids, decor, stats = (build or G.build)(name, cfg)
    gun = np.array(site['gun_local_pos'], float)
    clouds, shape_of, pivots = moving_vertices()
    stand_ins = decor_solids(decor) if with_decor else []
    obstacles = list(solids) + stand_ins + list(extra)
    names_turn, names_pitch = np.array(turn_names(shape_of)), np.array(shape_of['pitch'])
    conflicts = []
    total = 0
    reach = {'max_radius': 0.0}
    for yaw in sample(-E.YAW_LIMIT, E.YAW_LIMIT, yaw_step):
        for pitch in sample(E.PITCH_MIN, E.PITCH_MAX, pitch_step):
            total += 1
            turn, lift = pose_groups(clouds, pivots, yaw, pitch, shape_of)
            turn, lift = turn + gun, lift + gun
            r = float(max(np.max(np.hypot(turn[:, 0] - gun[0], turn[:, 1] - gun[1])),
                          np.max(np.hypot(lift[:, 0] - gun[0], lift[:, 1] - gun[1]))))
            reach['max_radius'] = max(reach['max_radius'], r)
            for si, s in enumerate(obstacles):
                origin = 'solid' if si < len(solids) else 'decor' if si < len(solids) + len(stand_ins) else 'extra'
                turn_shrink = -turn_clearance if (turn_clearance is not None and s['t'] != 'prism') else SHRINK
                for P, nm, shrink in ((turn, names_turn, turn_shrink), (lift, names_pitch, -clearance)):
                    m = solid_mask(s, P, shrink)
                    if m.any():
                        hit = sorted({nm[i] for i in np.nonzero(m)[0]})
                        conflicts.append({'yaw': yaw, 'pitch': pitch, 'solid': si, 'kind': s['t'], 'shapes': hit,
                                          'vertices': int(m.sum()), 'origin': origin})
    return {'site': name, 'poses': total, 'conflicts': conflicts, 'max_radius': round(reach['max_radius'], 1),
            'obstacles': len(obstacles)}


if __name__ == '__main__':
    cfg = json.loads((ROOT / 'config.json').read_text())
    report = [check(n, cfg) for n in ('este', 'oeste')]
    if '--json' in sys.argv:
        print(json.dumps(report, indent=1))
    else:
        for r in report:
            print('%-6s poses=%d obstacles=%d max radius=%.1f conflicts=%d' % (r['site'], r['poses'], r['obstacles'],
                                                                              r['max_radius'], len(r['conflicts'])))
            for c in r['conflicts'][:30]:
                print('   yaw %+4d pitch %+4d  %s #%d (%s) hit by %s (%d vertices)' % (
                    c['yaw'], c['pitch'], c['kind'], c['solid'], c['origin'], ', '.join(c['shapes']), c['vertices']))
    sys.exit(0 if all(not r['conflicts'] for r in report) else 1)
