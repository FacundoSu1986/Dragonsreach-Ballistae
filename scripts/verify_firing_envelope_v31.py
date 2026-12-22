"""v31: does anything of the new bastions stand in the barrel's way? (pure Python, no engine)

Samples the whole firing sector (yaw -60..+60, pitch -42..+15) and, for each pose, tests

  * the BOLT: the ballistic arc from the muzzle (speed 5400, gravity 240.345) for 700 u of travel;
  * the BARREL: the bore line from the elevation pivot to the muzzle, with the barrel's radius;

against every solid the platform exports as Havok (boxes, oriented boxes, prisms). The rails, finials and
rims the design keeps are all outside the sector; this proves it with the exact collision list.

The pivot / muzzle numbers are the NIF's: CTRL_ELEVACION at z=117 over the gun root, ProjectileNode at
(0, -224, +19.6) in the elevation frame (see scripts/bajar_ballesta.py and GuardRuntime.cpp).

    python scripts/verify_firing_envelope_v31.py [--json]
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import platforms_v31_geometry as G

PIVOT_Z = 117.0
MUZZLE = (0.0, -224.0, 19.6)       # elevation frame
BARREL_RADIUS = 9.0
BOLT_RADIUS = 2.2
SPEED, GRAVITY = 5400.0, 240.345
# The sector the DLL lets a post reach: GuardYawLimit / GuardPitchMin / GuardPitchMax in
# native/include/Astra/GuardPolicy.h (tests/test_v31_voladizos.py keeps both in step).
YAW_LIMIT = 60
PITCH_MIN, PITCH_MAX = -42, 15
YAW_STEP, PITCH_STEP = 5, 3


def rot(yaw_deg, pitch_deg):
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    cy, sy, cp, sp = math.cos(y), math.sin(y), math.cos(p), math.sin(p)

    def apply(v):
        # pitch about +X by -pitch (the DLL writes rx(-pitch)), then yaw about +Z
        x, yv, z = v
        y1 = cp * yv + sp * z
        z1 = -sp * yv + cp * z
        return (cy * x - sy * y1, sy * x + cy * y1, z1)
    return apply


def inside(solid, p, pad=0.0):
    t = solid['t']
    if t == 'box':
        lo, hi = solid['lo'], solid['hi']
        return all(lo[i] - pad <= p[i] <= hi[i] + pad for i in range(3))
    if t == 'obb':
        c, axes, h = solid['c'], solid['ax'], solid['h']
        d = (p[0] - c[0], p[1] - c[1], p[2] - c[2])
        return all(abs(sum(d[i] * axes[k][i] for i in range(3))) <= h[k] + pad for k in range(3))
    if t == 'prism':
        if not (solid['z0'] - pad <= p[2] <= solid['z1'] + pad):
            return False
        poly = solid['poly']
        if poly[0] == poly[-1]:
            poly = poly[:-1]
        n = len(poly)
        sign = 0
        outside = False
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            cr = (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1)
            if abs(cr) < 1e-9:
                continue
            s = 1 if cr > 0 else -1
            if sign == 0:
                sign = s
            elif s != sign:
                outside = True
                break
        if not outside:
            return True
        # outside the footprint: still a hit when closer than `pad` to an edge (the barrel and the bolt have radius)
        if pad <= 0:
            return False
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            dx, dy = x2 - x1, y2 - y1
            u = max(0.0, min(1.0, ((p[0] - x1) * dx + (p[1] - y1) * dy) / (dx * dx + dy * dy or 1.0)))
            if math.hypot(p[0] - (x1 + u * dx), p[1] - (y1 + u * dy)) <= pad:
                return True
        return False
    raise ValueError(t)


def extent(solid):
    """Axis-aligned (lo, hi) of a solid: a cheap pre-filter, exact enough because `inside` decides."""
    t = solid['t']
    if t == 'box':
        return tuple(solid['lo']), tuple(solid['hi'])
    if t == 'obb':
        c, axes, h = solid['c'], solid['ax'], solid['h']
        r = [sum(abs(axes[k][i]) * h[k] for k in range(3)) for i in range(3)]
        return tuple(c[i] - r[i] for i in range(3)), tuple(c[i] + r[i] for i in range(3))
    if t == 'prism':
        xs = [p[0] for p in solid['poly']]
        ys = [p[1] for p in solid['poly']]
        return (min(xs), min(ys), solid['z0']), (max(xs), max(ys), solid['z1'])
    raise ValueError(t)


def sweep(solids, origin, gun, yaw, pitch, extents=None):
    """Return the first (kind, solid index, distance) the bolt or the barrel meets, or None."""
    extents = extents or [extent(s) for s in solids]
    to_world = rot(yaw, pitch)
    muzzle_local = (MUZZLE[0], MUZZLE[1], MUZZLE[2])
    # pivot in gun-root frame: (0, 0, 117); the elevation frame hangs from it
    m = to_world(muzzle_local)
    muzzle = (gun[0] + m[0], gun[1] + m[1], gun[2] + PIVOT_Z + m[2])
    bore = to_world((0.0, -1.0, 0.0))

    def first_hit(p, pad):
        for si, s in enumerate(solids):
            lo, hi = extents[si]
            if all(lo[i] - pad <= p[i] <= hi[i] + pad for i in range(3)) and inside(s, p, pad):
                return si
        return None
    # barrel: from the pivot to the muzzle
    pivot = (gun[0], gun[1], gun[2] + PIVOT_Z)
    for k in range(0, 61):
        f = k / 60.0
        p = tuple(pivot[i] + (muzzle[i] - pivot[i]) * f for i in range(3))
        si = first_hit(p, BARREL_RADIUS)
        if si is not None:
            return ('barrel', si, f)
    # bolt: 700 u of travel beyond the muzzle
    t = 0.0
    while t <= 700.0:
        drop = 0.5 * GRAVITY * (t / SPEED) ** 2
        p = (muzzle[0] + bore[0] * t, muzzle[1] + bore[1] * t, muzzle[2] + bore[2] * t - drop)
        si = first_hit(p, BOLT_RADIUS)
        if si is not None:
            return ('bolt', si, t)
        t += 1.0
    return None


def check(name, cfg, yaw_step=YAW_STEP, pitch_step=PITCH_STEP, solids=None, build=None):
    """`build`: geometry module's build() (default the v31 bastions; v33 passes platforms_v33_geometry.build)."""
    site, parts, built, decor, stats = (build or G.build)(name, cfg)
    solids = built if solids is None else solids
    extents = [extent(s) for s in solids]
    gun = (site['gun_local_pos'][0], site['gun_local_pos'][1], site['gun_local_pos'][2])
    # solids that belong to the walk-up route are far from the barrel; keep everything for honesty
    worst = []
    blocked = 0
    total = 0
    for yaw in range(-YAW_LIMIT, YAW_LIMIT + 1, yaw_step):
        for pitch in range(PITCH_MIN, PITCH_MAX + 1, pitch_step):
            total += 1
            hit = sweep(solids, None, gun, yaw, pitch, extents)
            if hit:
                blocked += 1
                worst.append({'yaw': yaw, 'pitch': pitch, 'kind': hit[0], 'solid': hit[1], 'at': round(hit[2], 1),
                              'what': solids[hit[1]]['t']})
    return {'site': name, 'samples': total, 'blocked': blocked, 'blocked_poses': worst[:25]}


if __name__ == '__main__':
    cfg = json.loads((ROOT / 'config.json').read_text())
    report = [check(n, cfg) for n in ('este', 'oeste')]
    if '--json' in sys.argv:
        print(json.dumps(report, indent=1))
    else:
        for r in report:
            print('%-6s samples=%d blocked=%d' % (r['site'], r['samples'], r['blocked']))
            for b in r['blocked_poses']:
                print('   yaw %+4d pitch %+4d  %s hits solid #%d (%s) at %.1f' % (b['yaw'], b['pitch'], b['kind'], b['solid'], b['what'], b['at']))
    sys.exit(0 if all(r['blocked'] == 0 for r in report) else 1)
