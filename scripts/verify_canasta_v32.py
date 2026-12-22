"""v32: does the hanging basket clear the gun it hangs from, at every elevation and every turn?

The basket (OPERADOR_SOPORTE subtree) only translates vertically: the DLL writes dz = colgado(pitch)[0] into the
node (GuardRuntime.cpp hangBasket). The chains (CADENA_I/D) are re-aimed from the basket's eye to the cradle's eye.
This samples the pitch range in 1 degree steps and measures, on surface samples of the exported meshes:

  * basket (guard, tub, frame, fittings)  vs  cradle (everything under CTRL_ELEVACION, hanger bracket included);
  * chains                                vs  cradle and basket (except the eye each chain hangs from);
  * basket                                vs  the guide posts (except the floor and the collars they run through);
  * basket                                vs  the deck (z = 0) and the pedestal base, which does NOT turn (yaw sweep);
  * guide posts and basket                vs  the turntable;
  * the guard (not his hands, which hold the handlebar) vs the tub's wall, frame and fittings.

The guide's brazo crosses the pedestal base when the gun turns (as the v31 support arm did): reported, no limit.

    python scripts/verify_canasta_v32.py [--json]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import build_operador_malla as BO

GUN_NIF = ROOT / 'mod/meshes/AstraAsedio/ballesta_guardia.nif'
YAW_NODE, PITCH_NODE, BASKET_NODE = 'CTRL_GIRO_360', 'CTRL_ELEVACION', 'OPERADOR_SOPORTE'
STEP = 1.5                       # surface sample spacing (u)
CLEAR = 2.0                      # required gap between separate parts
EYE = 6.0                        # a chain may touch its own eyes within this distance of the end point
YAW_LIMIT = 60


def policy():
    text = (ROOT / 'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8')
    import re
    lo = float(re.search(r'constexpr double GuardPitchMin=(-?[0-9.]+)', text).group(1))
    hi = float(re.search(r'constexpr double GuardPitchMax=(-?[0-9.]+)', text).group(1))
    return lo, hi


def rx(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, s], [0, -s, c]])        # the DLL's rx(-pitch)


def rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def surface(P, T, step=STEP):
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    out = [P]
    L = np.maximum(np.linalg.norm(B - A, axis=1), np.maximum(np.linalg.norm(C - A, axis=1), np.linalg.norm(C - B, axis=1)))
    n = np.clip(np.ceil(L / step).astype(int), 1, 60)
    for k in np.unique(n):
        m = n == k
        if k <= 1:
            out.append((A[m] + B[m] + C[m]) / 3)
            continue
        for i in range(k + 1):
            for j in range(k + 1 - i):
                out.append(A[m] + i / k * (B[m] - A[m]) + j / k * (C[m] - A[m]))
    return thin(np.vstack(out))


def thin(P, cell=1.0):
    """One sample per `cell` voxel: the checks only need the surface, not every duplicate."""
    k = np.floor(P / cell).astype(np.int64)
    _, i = np.unique(k, axis=0, return_index=True)
    return P[np.sort(i)]


def load(nif_path=GUN_NIF, addon=BO.ADDON):
    """{group: [(shape name, surface samples in gun-root coordinates at rest)]}; chains in their node frame."""
    sys.path.insert(0, str(addon))
    from pyn.pynifly import NifFile
    nif = NifFile(str(nif_path))
    cache = {}

    def world(node):
        if node.name in cache:
            return cache[node.name]
        loc = BO.M(node.transform)
        p = node.parent
        w = (world(p) @ loc) if (p is not None and p.name in nif.nodes) else loc
        cache[node.name] = w
        return w

    groups = {'cradle': [], 'turn': [], 'base': [], 'basket': [], 'chain': []}
    for shape in nif.shapes:
        chain = []
        parent = shape.parent
        while parent is not None:
            chain.append(parent.name)
            parent = parent.parent
        P = np.array(shape.verts, float)
        T = np.array(shape.tris, int)
        if shape.name.startswith('CadenaForma_'):
            groups['chain'].append((shape.name, surface((BO.M(shape.transform)[:3, :3] @ P.T).T + BO.M(shape.transform)[:3, 3], T)))
            continue
        W = world(shape.parent) @ BO.M(shape.transform)
        S = surface((W[:3, :3] @ P.T).T + W[:3, 3], T)
        if BASKET_NODE in chain:
            groups['basket'].append((shape.name, S))
        elif PITCH_NODE in chain:
            groups['cradle'].append((shape.name, S))
        elif YAW_NODE in chain:
            groups['turn'].append((shape.name, S))
        else:
            groups['base'].append((shape.name, S))
    return groups


def chain_points(samples, side_x, pitch):
    """Chain samples (node frame: +Z from the basket eye to the cradle eye) placed like hangBasket does."""
    dz, A, B = BO.colgado(pitch)
    A = np.array([side_x, A[1], A[2]])
    B = np.array([side_x, B[1], B[2]])
    R = BO.rot_from_z(A - B)
    return (R @ samples.T).T + B, A, B


def check(nif_path=GUN_NIF, pitch_range=None, yaw_step=5):
    lo, hi = pitch_range or policy()
    g = load(nif_path)
    PIVOT = np.array([0.0, 0.0, BO.PITCH_PIVOT_Z])
    cradle = np.vstack([s for _, s in g['cradle']])
    guide = np.vstack([s for n, s in g['turn'] if n.startswith('Guia_')])
    turntable = np.vstack([s for n, s in g['turn'] if not n.startswith('Guia_')])
    base = np.vstack([s for _, s in g['base']])
    # parts of the basket the guide posts are allowed to run through: the floor disc and the collars
    r_axes = lambda P: np.minimum(np.hypot(P[:, 0] - BO.GUIA_X, P[:, 1] - BO.GUIA_Y), np.hypot(P[:, 0] + BO.GUIA_X, P[:, 1] - BO.GUIA_Y))
    basket_all = np.vstack([s for _, s in g['basket']])
    pierced = (r_axes(basket_all) < 6.5) & (
        (basket_all[:, 2] <= BO.PISO_Z + 2.5) | (basket_all[:, 2] >= BO.PISO_Z + BO.CANASTA_ALTO - 5.5))
    basket_free = basket_all[~pierced]
    # the guard inside the tub: everything but the hands (they hold the handlebar) against the tub's wall and fittings
    guard = np.vstack([s for n, s in g['basket'] if n.startswith('Guardia_') and 'Hand' not in n])
    tub = np.vstack([s for n, s in g['basket'] if n in ('Canasta_duelas', 'Canasta_herrajes', 'Canasta_bastidor')])
    tub = tub[tub[:, 2] > BO.PISO_Z + 0.5]                          # the floor is where the boots stand
    t_guide, t_turntable, t_base, t_cradle = cKDTree(guide), cKDTree(turntable), cKDTree(base), cKDTree(cradle)
    near_base = lambda P: P[(np.hypot(P[:, 0], P[:, 1]) < 150.0) & (P[:, 2] < 110.0)]
    worst = {}
    FAR = 12.0                   # distances beyond this are reported as FAR (nothing to learn from them)

    def note(key, d, pitch):
        if key not in worst or d < worst[key][0]:
            worst[key] = (round(float(d), 2), pitch)

    note('guard-tub', min(float(cKDTree(tub).query(guard, distance_upper_bound=FAR)[0].min()), FAR), 0.0)
    pitches = [float(p) for p in range(int(math.ceil(lo)), int(math.floor(hi)) + 1)]
    for pitch in pitches:
        dz = BO.colgado(pitch)[0]
        # the cradle is measured in its own (rest) frame: the other parts are brought into it
        into_cradle = lambda P: (rx(pitch).T @ (P - PIVOT).T).T + PIVOT
        dist = lambda tree, P: min(float(tree.query(P, distance_upper_bound=FAR)[0].min()), FAR) if len(P) else FAR
        moved = basket_all + [0, 0, dz]
        note('basket-cradle', dist(t_cradle, into_cradle(moved)), pitch)
        note('basket-guide', dist(t_guide, basket_free + [0, 0, dz]), pitch)
        note('basket-turntable', dist(t_turntable, moved), pitch)
        note('basket-deck', moved[:, 2].min(), pitch)
        note('guide-cradle', dist(t_cradle, into_cradle(guide)), pitch)
        t_basket = cKDTree(moved)
        for name, samples in g['chain']:
            sx = BO.CADENA_A[0] if name.endswith('_I') else -BO.CADENA_A[0]
            C, A, B = chain_points(samples, sx, pitch)
            free_top = np.linalg.norm(C - A, axis=1) > EYE
            free_bottom = np.linalg.norm(C - B, axis=1) > EYE
            note('chain-cradle', dist(t_cradle, into_cradle(C[free_top])), pitch)
            note('chain-basket', dist(t_basket, C[free_bottom]), pitch)
            note('chain-length', -abs(np.linalg.norm(A - B) - BO.CADENA_L), pitch)
        # the pedestal base does not turn: sweep the basket and the guide around it
        low = near_base(moved)
        for yaw in range(-YAW_LIMIT, YAW_LIMIT + 1, yaw_step):
            note('basket-base', dist(t_base, (rz(yaw) @ low.T).T), pitch)
    for yaw in range(-YAW_LIMIT, YAW_LIMIT + 1, yaw_step):
        note('guide-base', dist(t_base, (rz(yaw) @ near_base(guide).T).T), 0.0)
    limits = {'basket-cradle': CLEAR, 'basket-guide': 1.5, 'basket-turntable': CLEAR, 'basket-deck': 2.0,
              'guide-cradle': CLEAR, 'chain-cradle': 1.0, 'chain-basket': 1.0, 'chain-length': -0.01,
              'basket-base': CLEAR, 'guard-tub': 1.0, 'guide-base': None}
    failures = {k: v for k, v in worst.items() if limits.get(k) is not None and v[0] < limits[k]}
    return {'pitch_range': (lo, hi), 'worst': worst, 'limits': limits, 'failures': failures}


if __name__ == '__main__':
    r = check()
    if '--json' in sys.argv:
        print(json.dumps(r, indent=1))
    else:
        print('pitch %+.0f..%+.0f' % r['pitch_range'])
        for k, (d, p) in sorted(r['worst'].items()):
            lim = r['limits'].get(k)
            print('  %-17s min %7.2f at pitch %+5.1f  (limit %s)%s' % (k, d, p, lim, '  FAIL' if k in r['failures'] else ''))
    sys.exit(1 if r['failures'] else 0)
