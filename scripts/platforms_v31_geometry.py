"""v31 cantilever bastions of the two Whiterun gate towers, in platform-local Skyrim units (pure Python).

Why a redesign (2026-10-12): the v15 platforms were flat slabs with a 48 u rail all round. The rail in front
of the ballista (a 46 u stockade, 199-209 u ahead of the gun axis) capped the elevation of the barrel at
about -23 degrees on the centre line and -15 degrees at 50 degrees of yaw, so the guard could track but not
hit anything below that. The deck is now a ROUND PROW concentric with the gun: every direction of the
+-60 degree firing sector meets the same edge at the same radius, with no rail, no kerb and no beam
sticking out beyond it.

Second pass (2026-10-12 evening, from the in-game log): the first prow had radius 222 and the barrel could
not go below -30 degrees without touching it, but the targets sit 35-45 degrees below the guns (the player
on the road, the plains under the hill). The barrel assembly clears a round edge of radius 114 down to -42
degrees (7 u over the rim; its own pedestal feet start touching at -45), so the prow is now just a collar
around the pedestal: the gun sits at the very tip, which is what lets it look down.

Shape (plan view, +y towards the wall, the gun at (0, y_g) looking along -y):

      wall --- rear rail with the gate gap (bridge / stair arrival, unchanged)
       |   rectangular back deck, boards along y, side rails of squared posts
       |   finial posts + banners at the four corners
     --+-- y = y_g : wing edge (x 114..267) ----------------------------
          (_)   round prow, radius 114: one ring of fan boards, rim of 16 beams, nothing above the deck

Everything is own geometry on the three vanilla stockade textures (wood bark, planks, "extra" = end grain,
wood squares and an iron plate with three rivets). Vanilla Whiterun shields and banners are added afterwards
by decorate_platforms_v31.py (nifly, shader flags sanitised); this module only reserves their places
(`decor`).

Return of build(name, cfg): (site, parts, collision, decor, stats)
  parts      list of {'name','verts','faces','uvs','face_uvs'?,'mats','kind'} as tower_v12_geometry (merge_own)
  collision  list of solids: {'t':'box','lo','hi'} | {'t':'prism','poly','z0','z1'} | {'t':'obb','c','ax','h'}
  decor      list of {'kind':'shield'|'banner', 'pos','yaw','scale',...} in platform-local units
"""
import math
import random
import zlib
from pathlib import Path

import platforms_v15_geometry as OLD
import rustico_v11 as R
from tower_v12_geometry import Tower, PLANK_STRIPES

ROOT = Path(__file__).resolve().parents[1]

# --- design constants (platform-local units; 70 u = 1 m) -------------------------------------------------
R_RIM = 114.0            # outer radius of the prow rim: the barrel assembly is >= 7 u above it at -42 degrees
R_RIM_CENTER = 107.0     # rim beams are 14 wide
R_BOARD_OUT = 100.0      # fan boards end under the rim; the pedestal feet reach r = 92
R_FAN_IN = 84.0          # the gun's pedestal (158 x 158) hides everything inside
SIDE_X = 260.0           # rim beam centre line of the back deck sides
ARM_REACH = 162.0        # the bow arms' tips swing to this plan radius when the barrel is depressed (measured on the NIF)
WING_RAIL_IN = 180.0     # the wing front rails start outside that reach
RIM_W, RIM_H = 14.0, 20.0
RIM_TOP = 1.5            # rim stands 1.5 u proud of the boards
BOARD_T = 8.0
RAIL_H = 56.0            # posts
RAIL_TOP_Z = 46.0        # top rail
RAIL_MID_Z = 23.0
FINIAL_H = 150.0
GATE_POST_H = 104.0
BANNER_Z = 140.0         # height of the banner bars above the deck
BANNER_SCALE = 0.8       # the vanilla horse banner is 90 x 157 u
HORN_LEN, HORN_TILT = 52.0, 32.0   # crossed gable boards on top of the finials (the Nord roof-gable look)
SHIELD_D = 56.0          # scaled vanilla shield diameter (vanilla 103)
SHIELD_STEP = 62.0

# iron plate of StockadeExtra01 (UV box in Blender coordinates, V flipped): flat dark metal / rivet plate / clean wood square
IRON_UV = (0.665, 0.865, 0.025, 0.065)
RIVET_UV = (0.63, 0.88, 0.02, 0.165)
WOOD_UV = (0.47, 0.59, 0.03, 0.15)


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _len(a): return math.sqrt(_dot(a, a))
def _unit(a):
    n = _len(a)
    return (a[0] / n, a[1] / n, a[2] / n)


class Builder:
    def __init__(self, name, cfg):
        self.name = name
        self.t = Tower(cfg)
        self.seed = self.t.seed
        self.site = OLD.site(name)
        self.d = self.site['deck_local_z']
        floors = self.site['floor_boxes']
        self.y_r = floors[0]['hi'][1]
        self.y_g = self.site['gun_local_pos'][1]
        self.parts = self.t.parts
        self.collision = []
        self.decor = []
        self.east = name == 'este'

    # ---- random --------------------------------------------------------------------------------
    def rng(self, key):
        return random.Random((self.seed * 7919) ^ zlib.crc32((self.name + key).encode()))

    # ---- squared timber and boards ---------------------------------------------------------------
    def beam(self, name, a, b, width, height, up=(0, 0, 1), solid=False, kind='beam'):
        """Squared timber whose cross-section is centred on the line a-b; `height` along `up`, `width` across."""
        ax = _sub(b, a)
        length = _len(ax)
        mid = _mul(_add(a, b), 0.5)
        axu = _unit(ax)
        upv = _sub(up, _mul(axu, _dot(up, axu)))
        if _len(upv) < 1e-6:                              # `up` parallel to the axis (vertical posts): pick a horizontal one
            upv = _sub((1.0, 0.0, 0.0), _mul(axu, axu[0]))
        upv = _unit(upv)
        # tablon puts the top face on `center`: raise the centre by half the height along `up`
        centre = _add(mid, _mul(upv, height / 2.0))
        self.t.plank(name, centre, _unit(ax), upv, length, width, height, fixed_width=True, kind=kind, twist=0)
        if solid:
            self.obb(a, b, width, height, upv)

    def obb(self, a, b, width, height, up=(0, 0, 1)):
        ax = _unit(_sub(b, a))
        upv = _sub(up, _mul(ax, _dot(up, ax)))
        if _len(upv) < 1e-6:                              # vertical solids: any horizontal direction will do
            upv = _sub((1.0, 0.0, 0.0), _mul(ax, ax[0]))
        upv = _unit(upv)
        side = _cross(upv, ax)
        self.collision.append({'t': 'obb', 'c': _mul(_add(a, b), 0.5), 'ax': (ax, side, upv),
                               'h': (_len(_sub(b, a)) / 2.0, width / 2.0, height / 2.0)})

    def box_solid(self, lo, hi):
        self.collision.append({'t': 'box', 'lo': tuple(lo), 'hi': tuple(hi)})

    # ---- own primitives ----------------------------------------------------------------------------
    def _solid(self, name, verts, quads, uv_box, key='stockade_extra', kind='iron', centre=None):
        """Convex solid made of quads; outward winding is enforced against `centre`. UV: the box mapped per face."""
        centre = centre or tuple(sum(v[i] for v in verts) / len(verts) for i in range(3))
        faces, face_uvs = [], []
        u0, u1, v0, v1 = uv_box
        for q in quads:
            pts = [verts[i] for i in q]
            n = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
            if _dot(n, _sub(pts[0], centre)) < 0:
                q = tuple(reversed(q))
            faces.append(tuple(q))
            face_uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)][:len(q)] if len(q) == 4 else [(u0, v0), (u1, v0), ((u0 + u1) / 2, v1)])
        self.parts.append({'name': name, 'verts': verts, 'faces': faces, 'uvs': [(0, 0)] * len(verts),
                           'face_uvs': face_uvs, 'mats': [key] * len(faces), 'kind': kind})

    def iron_box(self, name, centre, ax, up, length, width, height, uv=IRON_UV, key='stockade_extra'):
        ax = _unit(ax)
        upv = _unit(_sub(up, _mul(ax, _dot(up, ax))))
        side = _cross(upv, ax)
        hx, hy, hz = length / 2.0, width / 2.0, height / 2.0
        verts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    verts.append(_add(centre, _add(_add(_mul(ax, sx * hx), _mul(side, sy * hy)), _mul(upv, sz * hz))))
        # index = sx*4 + sy*2 + sz with sx,sy,sz in (0,1)
        quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        self._solid(name, verts, quads, uv, key=key, centre=centre)

    def pyramid_cap(self, name, centre, base, height, uv=WOOD_UV):
        """A square cap with a low pyramid roof: wood square, chamfered look for posts."""
        cx, cy, cz = centre
        h = base / 2.0
        top = base * 0.18
        verts = [(cx - h, cy - h, cz), (cx + h, cy - h, cz), (cx + h, cy + h, cz), (cx - h, cy + h, cz),
                 (cx - top, cy - top, cz + height), (cx + top, cy - top, cz + height),
                 (cx + top, cy + top, cz + height), (cx - top, cy + top, cz + height)]
        quads = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
        self._solid(name, verts, quads, uv, key='stockade_extra', kind='cap', centre=(cx, cy, cz + height / 2.0))

    def wedge(self, name, phi0, phi1, r0, r1, z_top):
        """A board of the prow fan: a trapezoid prism between two radii and two angles about the gun axis."""
        cx, cy = 0.0, self.y_g
        rng = self.rng(name)
        lo, hi = rng.choice(PLANK_STRIPES)
        v0 = rng.uniform(0.0, 1.0)
        gap = math.radians(0.28)
        a0, a1 = phi0 + gap, phi1 - gap
        pts = [(r0, a0), (r0, a1), (r1, a1), (r1, a0)]
        top = [(cx + r * math.cos(a), cy - r * math.sin(a), z_top) for r, a in pts]
        bot = [(x, y, z_top - BOARD_T) for x, y, _ in top]
        verts = top + bot
        quads = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        faces, uvs_f = [], []
        centre = (cx + (r0 + r1) / 2 * math.cos((phi0 + phi1) / 2), cy - (r0 + r1) / 2 * math.sin((phi0 + phi1) / 2), z_top - BOARD_T / 2)
        for qi, q in enumerate(quads):
            pts3 = [verts[i] for i in q]
            n = _cross(_sub(pts3[1], pts3[0]), _sub(pts3[2], pts3[0]))
            if _dot(n, _sub(pts3[0], centre)) < 0:
                q = tuple(reversed(q))
            faces.append(tuple(q))
        # UV: top/bottom - board stripe across (angle), position along (radius); sides - narrow slice of the stripe
        def uv_of(i, side_face):
            idx = i % 4
            r, a = pts[idx]
            s = (a - a0) / (a1 - a0) if a1 != a0 else 0.0
            if side_face:
                return (lo + 0.004 + 0.02 * (0.0 if i < 4 else 1.0), v0 + r / 256.0)
            return (lo + s * (hi - lo), v0 + r / 256.0)
        for qi, q in enumerate(faces):
            side_face = qi >= 2
            uvs_f.append([uv_of(i, side_face) for i in q])
        self.parts.append({'name': name, 'verts': verts, 'faces': faces, 'uvs': [(0, 0)] * len(verts), 'face_uvs': uvs_f,
                           'mats': ['stockade_planks'] * len(faces), 'kind': 'deck'})

    def disc(self, name, r, z_top, sides=16):
        """The hub of the fan (hidden by the pedestal): a regular polygon prism, half over the back deck."""
        cx, cy = 0.0, self.y_g
        rng = self.rng(name)
        lo, hi = rng.choice(PLANK_STRIPES)
        v0 = rng.uniform(0.0, 1.0)
        top = [(cx + r * math.cos(2 * math.pi * i / sides), cy + r * math.sin(2 * math.pi * i / sides), z_top) for i in range(sides)]
        bot = [(x, y, z_top - BOARD_T) for x, y, _ in top]
        verts = top + bot
        faces = [tuple(range(sides)), tuple(reversed(range(sides, 2 * sides)))]
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((i, sides + i, sides + j, j))
        # outward test for the side quads
        fixed = []
        for f in faces:
            fixed.append(f)
        uvs_f = []
        for f in fixed:
            uvs_f.append([(lo + ((verts[i][0] + r) / (2 * r)) * (hi - lo), v0 + verts[i][1] / 256.0) for i in f])
        self.parts.append({'name': name, 'verts': verts, 'faces': fixed, 'uvs': [(0, 0)] * len(verts), 'face_uvs': uvs_f,
                           'mats': ['stockade_planks'] * len(fixed), 'kind': 'deck'})

    # ---- composition ----------------------------------------------------------------------------------
    def arc_point(self, r, phi, z):
        return (r * math.cos(phi), self.y_g - r * math.sin(phi), z)

    def back_deck(self):
        d, y_r, y_g = self.d, self.y_r, self.y_g
        x_in = SIDE_X - RIM_W / 2.0                      # boards end under the side rims
        n = 20
        w = 2 * x_in / n
        # cross beam stations (joints of the boards sit on them)
        stations = []
        y = y_r - 18.0
        while y > y_g + 24.0:
            stations.append(y)
            y -= 80.0
        stations.append(y_g + 8.0)
        for i in range(n):
            xc = -x_in + w * (i + 0.5)
            rng = self.rng('board%d' % i)
            joint = rng.choice(stations[1:-1]) if len(stations) > 2 else None
            if joint is None or rng.random() < 0.18:
                ends = [(y_r, y_g)]
            else:
                ends = [(y_r, joint + 1.0), (joint - 1.0, y_g)]
            for k, (ya, yb) in enumerate(ends):
                ya2 = ya + rng.uniform(-1.5, 2.0) * (k == 0)
                self.t.plank('BackBoard%02d_%d' % (i, k), (xc, (ya2 + yb) / 2.0, d), (0, 1, 0), (0, 0, 1),
                             abs(ya2 - yb), w - 0.8, BOARD_T, fixed_width=True, kind='deck', twist=0.3)
        # joists
        for j, ys in enumerate(stations):
            self.beam('CrossJoist%d' % j, (-x_in - 6, ys, d - BOARD_T - 6.0), (x_in + 6, ys, d - BOARD_T - 6.0), 12, 12)
            self.box_solid((-x_in - 6, ys - 6, d - BOARD_T - 12.0), (x_in + 6, ys + 6, d - BOARD_T))
        for x in (-96.0, 96.0):
            self.beam('MainBeam%+d' % x, (x, y_r + 20.0, d - BOARD_T - 12.0 - 11.0), (x, y_g, d - BOARD_T - 12.0 - 11.0), 20, 22, solid=True)
        # the platform keeps a deck slab as walking collision: boards down to the joists
        self.collision.append({'t': 'prism', 'poly': [(-SIDE_X - 7, y_r), (SIDE_X + 7, y_r), (SIDE_X + 7, y_g), (-SIDE_X - 7, y_g)],
                               'z0': d - 12.0, 'z1': d})
        # side rims
        for s in (-1, 1):
            self.beam('SideRim%+d' % s, (s * SIDE_X, y_r, d + RIM_TOP - RIM_H / 2.0), (s * SIDE_X, y_g, d + RIM_TOP - RIM_H / 2.0), RIM_W, RIM_H)
        # wing front edge (x between the prow rim and the side rim), nothing above 1.5 u
        for s in (-1, 1):
            xa, xb = s * (R_RIM - 2.0), s * (SIDE_X + RIM_W / 2.0)
            self.beam('WingRim%+d' % s, (xa, y_g - RIM_W / 2.0, d + RIM_TOP - RIM_H / 2.0), (xb, y_g - RIM_W / 2.0, d + RIM_TOP - RIM_H / 2.0), RIM_W, RIM_H)

    def rear_rim_and_rails(self):
        d, y_r, y_g = self.d, self.y_r, self.y_g
        gap = (62.0, 130.0) if self.east else (-42.0, 42.0)
        runs = [(-SIDE_X - 7, gap[0]), (gap[1], SIDE_X + 7)]
        rail_runs = []      # (axis_start, axis_end, fixed, along)
        for k, (xa, xb) in enumerate(runs):
            self.beam('RearRim%d' % k, (xa, y_r, d + RIM_TOP - RIM_H / 2.0), (xb, y_r, d + RIM_TOP - RIM_H / 2.0), RIM_W, RIM_H, solid=False)
            rail_runs.append(('x', xa, xb, y_r))
        for s in (-1, 1):
            rail_runs.append(('y', y_r, y_g, s * SIDE_X))
        for s in (-1, 1):   # short wing front rail, outside the reach of the bow arms (they swing to r = 162 u)
            rail_runs.append(('x', s * WING_RAIL_IN, s * (SIDE_X + 7.0), y_g - RIM_W / 2.0))
        posts = []
        for axis, a, b, c in rail_runs:
            lo, hi = min(a, b), max(a, b)
            length = hi - lo
            n = max(1, int(round(length / 92.0)))
            pts = [lo + length * i / n for i in range(n + 1)]
            for p in pts:
                pos = (p, c) if axis == 'x' else (c, p)
                posts.append(pos)
                self.beam('Post_%s_%+04d_%+04d' % (axis, round(pos[0]), round(pos[1])),
                          (pos[0], pos[1], d), (pos[0], pos[1], d + RAIL_H), 9, 9)
                self.iron_box('PostCap_%+04d_%+04d' % (round(pos[0]), round(pos[1])), (pos[0], pos[1], d + RAIL_H + 1.2),
                              (1, 0, 0), (0, 0, 1), 11.5, 11.5, 2.4)
            for zc, th, nm in ((RAIL_TOP_Z, 7, 'Top'), (RAIL_MID_Z, 5, 'Mid')):
                if axis == 'x':
                    p0, p1 = (lo, c, d + zc), (hi, c, d + zc)
                else:
                    p0, p1 = (c, lo, d + zc), (c, hi, d + zc)
                self.beam('Rail%s_%s_%+04d' % (nm, axis, round(c)), p0, p1, 8, th)
            # collision: one slab per run
            if axis == 'x':
                self.box_solid((lo, c - 5, d), (hi, c + 5, d + RAIL_TOP_Z + 8))
            else:
                self.box_solid((c - 5, lo, d), (c + 5, hi, d + RAIL_TOP_Z + 8))
        self.rail_posts = posts
        self.rail_runs = rail_runs

    def finials(self):
        d, y_r, y_g = self.d, self.y_r, self.y_g
        spots = [(-SIDE_X, y_r), (SIDE_X, y_r), (-SIDE_X, y_g - RIM_W / 2.0), (SIDE_X, y_g - RIM_W / 2.0)]
        for i, (x, y) in enumerate(spots):
            self.beam('Finial%d' % i, (x, y, d - 8.0), (x, y, d + FINIAL_H), 17, 17)
            self.box_solid((x - 8.5, y - 8.5, d), (x + 8.5, y + 8.5, d + FINIAL_H))
            self.pyramid_cap('FinialCap%d' % i, (x, y, d + FINIAL_H), 21.0, 8.0)
            tilt = math.radians(HORN_TILT)
            hz = d + FINIAL_H + 10.0 + HORN_LEN / 2.0 * math.cos(tilt) * 0.9
            for sgn in (-1, 1):
                dx, dz = math.sin(tilt) * HORN_LEN / 2.0, math.cos(tilt) * HORN_LEN / 2.0
                a = (x - sgn * dx, y, hz - dz)
                b = (x + sgn * dx, y, hz + dz)
                self.beam('Horn%d_%d' % (i, sgn), a, b, 6, 7, up=(0, 1, 0))
            self.iron_box('HornBand%d' % i, (x, y, hz), (1, 0, 0), (0, 0, 1), 9.0, 10.0, 5.0)
            for k, z in enumerate((26.0, 88.0, 126.0)):
                self.iron_box('FinialBand%d_%d' % (i, k), (x, y, d + z), (1, 0, 0), (0, 0, 1), 19.0, 19.0, 5.0)
            # banner bar: a squared beam across the finial just below the cap, banner hangs from it facing -y
            bar_len = 92.0
            self.beam('BannerBar%d' % i, (x - bar_len / 2, y, d + BANNER_Z - 4.0), (x + bar_len / 2, y, d + BANNER_Z - 4.0), 7, 7)
            for sx in (-1, 1):
                self.iron_box('BannerBarEnd%d_%d' % (i, sx), (x + sx * bar_len / 2, y, d + BANNER_Z - 0.5), (1, 0, 0), (0, 0, 1), 4.0, 8.0, 8.0)
            tall = i < 2
            self.decor.append({'kind': 'banner', 'tall': tall, 'pos': (x, y - 9.0, d + BANNER_Z - 8.0), 'yaw': 90.0, 'scale': BANNER_SCALE,
                               'variant': i})
        # gate posts of the rear opening
        gap = (62.0, 130.0) if self.east else (-42.0, 42.0)
        for k, x in enumerate(gap):
            sgn = -1 if k == 0 else 1
            xc = x + sgn * 8.0 * 0
            self.beam('GatePost%d' % k, (xc, y_r, d - 8.0), (xc, y_r, d + GATE_POST_H), 15, 15)
            self.box_solid((xc - 7.5, y_r - 7.5, d), (xc + 7.5, y_r + 7.5, d + GATE_POST_H))
            self.pyramid_cap('GateCap%d' % k, (xc, y_r, d + GATE_POST_H), 19.0, 11.0)
            self.iron_box('GateBand%d' % k, (xc, y_r, d + 70.0), (1, 0, 0), (0, 0, 1), 17.0, 17.0, 5.0)

    def prow(self):
        d, y_g = self.d, self.y_g
        # hub + fan boards
        self.disc('Hub', R_FAN_IN + 2.0, d)
        for ring, (r0, r1, count) in enumerate(((R_FAN_IN, R_BOARD_OUT, 12),)):
            for i in range(count):
                phi0 = math.pi * i / count
                phi1 = math.pi * (i + 1) / count
                self.wedge('Fan%d_%02d' % (ring, i), phi0, phi1, r0, r1, d)
        # rim: 16 straight beams around the half circle
        n = 16
        for i in range(n):
            p0 = math.pi * i / n
            p1 = math.pi * (i + 1) / n
            zc = d + RIM_TOP - RIM_H / 2.0
            a = self.arc_point(R_RIM_CENTER, p0, zc)
            b = self.arc_point(R_RIM_CENTER, p1, zc)
            # lengthen by 1.5 u at both ends so the polygon closes without slivers
            ax = _unit(_sub(b, a))
            a = _sub(a, _mul(ax, 1.5))
            b = _add(b, _mul(ax, 1.5))
            self.beam('ProwRim%02d' % i, a, b, RIM_W, RIM_H)
            if i % 2 == 0:
                mid = _mul(_add(a, b), 0.5)
                self.iron_box('RimStrap%02d' % i, (mid[0], mid[1], d + RIM_TOP + 0.4), ax, (0, 0, 1), 16.0, RIM_W + 1.0, 1.0)
        # walking collision of the half disc: a polygon prism (24 sides at the rim outer radius)
        poly = [(R_RIM * math.cos(math.pi * i / 24), y_g - R_RIM * math.sin(math.pi * i / 24)) for i in range(25)]
        self.collision.append({'t': 'prism', 'poly': poly, 'z0': d - 12.0, 'z1': d})
        # under the fan: radial joists, a ring beam and the umbrella of the king post
        for i in range(13):
            phi = math.pi * i / 12
            a = self.arc_point(R_FAN_IN - 10.0, phi, d - BOARD_T - 6.0)
            b = self.arc_point(R_RIM_CENTER - 6.0, phi, d - BOARD_T - 6.0)
            self.beam('Radial%02d' % i, a, b, 10, 12)
        ring_r = 92.0
        m = 12
        for i in range(m):
            p0 = math.pi * i / m
            p1 = math.pi * (i + 1) / m
            self.beam('RingBeam%02d' % i, self.arc_point(ring_r, p0, d - BOARD_T - 18.0), self.arc_point(ring_r, p1, d - BOARD_T - 18.0), 10, 12)
        # king post
        kp = (0.0, y_g - 40.0)
        self.t.log('KingPost', (kp[0], kp[1], d - BOARD_T - 12.0), (kp[0], kp[1], d - 128.0), 13, sides=9, bend=(0, 0), taper=(0.0, 0.0))
        self.obb((kp[0], kp[1], d - BOARD_T - 12.0), (kp[0], kp[1], d - 128.0), 24, 24)
        self.pyramid_cap('KingPendant', (kp[0], kp[1], d - 128.0), 20.0, -16.0)
        for k, z in enumerate((-44.0, -112.0)):
            self.iron_box('KingBand%d' % k, (kp[0], kp[1], d + z), (1, 0, 0), (0, 0, 1), 30.0, 30.0, 6.0)
        # umbrella ribs to the rim ring
        for k, phi_deg in enumerate((18, 62, 118, 162)):
            phi = math.radians(phi_deg)
            tip = self.arc_point(R_RIM_CENTER - 14.0, phi, d - BOARD_T - 12.0)
            self.t.log('Rib%d' % k, (kp[0], kp[1], d - 116.0), tip, 7.0, sides=7, bend=(0, 0), taper=(0.0, 0.0))
            self.obb((kp[0], kp[1], d - 116.0), tip, 14, 14)
            self.iron_box('RibShoe%d' % k, tip, (1, 0, 0), (0, 0, 1), 15.0, 15.0, 5.0)
        # rim corbels: diagonal knees
        for k in range(1, 12):
            phi = math.pi * k / 12
            a = self.arc_point(R_RIM_CENTER - 4.0, phi, d - RIM_H + 3.0)
            b = self.arc_point(R_RIM_CENTER - 44.0, phi, d - 56.0)
            self.beam('Knee%02d' % k, a, b, 8, 9)
            self.iron_box('KneeStrap%02d' % k, _mul(_add(a, b), 0.5), _unit(_sub(b, a)), (0, 0, 1), 9.0, 10.0, 1.2)

    def supports(self):
        d, y_g = self.d, self.y_g
        site = self.site
        # wall braces: the old long diagonals, re-seated on the king post / prow, plus a shallow pair under the back deck
        for i, b in enumerate(site['braces']):
            a = tuple(b['a'])
            x = b['b'][0]
            tip = (x, y_g - 40.0, d - 40.0)
            self.t.log('WallBrace%d' % i, a, tip, 13, sides=8, bend=(0, 0), taper=(0.03, 0.05))
            self.obb(a, tip, 26, 26)
            wx, wy, wz = a
            self.beam('WallLedger%d' % i, (wx, wy + 3, wz - 44), (wx, wy + 3, wz + 52), 17, 12, up=(0, 1, 0))
            self.box_solid((wx - 9, wy - 8, wz - 44), (wx + 9, wy + 8, wz + 52))
            for k, dz in enumerate((-30.0, 28.0)):
                self.iron_box('LedgerStrap%d_%d' % (i, k), (wx, wy - 2, wz + dz), (1, 0, 0), (0, 0, 1), 21.0, 16.0, 4.0)
            # shallow brace to the back deck from the same wall point, offset 24 u outward
            tip2 = (x * 1.5, y_g + 110.0, d - 34.0)
            self.t.log('ShallowBrace%d' % i, (wx, wy, wz + 140.0), tip2, 10, sides=7, bend=(0, 0), taper=(0.03, 0.05))
            self.obb((wx, wy, wz + 140.0), tip2, 20, 20)

    def access_floors(self):
        """The stair / bridge / landing boxes of the original route, unchanged (they are the verified walk)."""
        floors = self.site['floor_boxes'][1:]
        t = self.t
        for b in floors:
            lo, hi = b['lo'], b['hi']
            nx = math.ceil((hi[0] - lo[0]) / 26)
            w = (hi[0] - lo[0]) / nx
            for i in range(nx):
                t.plank(b['name'] + 'Board' + str(i), [lo[0] + w * (i + .5), (lo[1] + hi[1]) / 2, hi[2] - 4],
                        (0, 1, 0), (0, 0, 1), hi[1] - lo[1], w, 8, fixed_width=True, twist=0)
            if b['kind'] == 'step':
                t.plank(b['name'] + 'Riser', [(lo[0] + hi[0]) / 2, lo[1] + 4, (lo[2] + hi[2]) / 2],
                        (0, 0, 1), (0, -1, 0), hi[2] - lo[2], hi[0] - lo[0], 8, fixed_width=True, twist=0)
            self.box_solid(lo, hi)
            z = min(lo[2] + 3, hi[2] - 14)
            t.log(b['name'] + 'Under', ((lo[0] + hi[0]) / 2, lo[1], z), ((lo[0] + hi[0]) / 2, hi[1], z), 6, bend=(0, 0))

    def shields(self):
        """Longship shields on the outer face of the side rails and the inner face of the rear rails."""
        d = self.d
        for axis, a, b, c in self.rail_runs:
            lo, hi = min(a, b), max(a, b)
            length = hi - lo
            if axis == 'x':
                if c > self.y_g - 20.0:       # rear run: shields on the inner (deck) face, i.e. facing -y
                    pass
                else:
                    continue                   # the short wing rails stay clear
            n = int((length - 24.0) // SHIELD_STEP)
            if n <= 0:
                continue
            start = lo + (length - (n - 1) * SHIELD_STEP) / 2.0
            for k in range(n):
                p = start + k * SHIELD_STEP
                variant = self.rng('shield%s%+d_%d' % (axis, round(c), k)).randrange(1, 8)
                if axis == 'y':
                    out = 1.0 if c > 0 else -1.0
                    pos = (c + out * 5.0, p, d + RAIL_H / 2.0 - 2.0)
                    yaw = 180.0 if out > 0 else 0.0       # vanilla shield front looks to -x
                else:
                    pos = (p, c - 5.0, d + RAIL_H / 2.0 - 2.0)   # inner face of the rear rail (towards -y)
                    yaw = 90.0
                self.decor.append({'kind': 'shield', 'variant': variant, 'pos': pos, 'yaw': yaw, 'scale': SHIELD_D / 103.0})


PROP_BRAZIER = 'architecture/whiterun/wrclutter/wrbrazier01.nif'     # origin at the bowl centre, base 80.1 u below
PROP_BARREL = 'clutter/barrel01.nif'                                  # origin at the base centre


def _props(self):
    """Whiterun iron brazier baskets and barrels in the rear corners, clear of the gate, the guard sweep (radius
    190 behind the gun) and the firing sector. Visual vanilla meshes + simple collision columns."""
    d, y_r = self.d, self.y_r
    bs, ws = 0.8, 0.9
    for sx in (-1, 1):
        cx, cy = sx * 205.0, y_r - 52.0
        self.decor.append({'kind': 'prop', 'rel': PROP_BRAZIER, 'pos': (cx, cy, d + 80.1 * bs), 'yaw': 45.0 * sx, 'scale': bs})
        self.box_solid((cx - 22, cy - 22, d), (cx + 22, cy + 22, d + 121.0 * bs))
    # (-110, y_r-30): a row of two against the rear rail, outside the radius (215 u) the telescopic links sweep
    barrels = [(-158.0, y_r - 40.0), (-110.0, y_r - 30.0), (158.0, y_r - 40.0)] if self.east else [(-158.0, y_r - 40.0), (158.0, y_r - 40.0)]
    for k, (cx, cy) in enumerate(barrels):
        self.decor.append({'kind': 'prop', 'rel': PROP_BARREL, 'pos': (cx, cy, d), 'yaw': 37.0 * k, 'scale': ws})
        self.box_solid((cx - 24, cy - 24, d), (cx + 24, cy + 24, d + 80.0 * ws))


Builder.props = _props


def build(name, cfg):
    b = Builder(name, cfg)
    b.back_deck()
    b.rear_rim_and_rails()
    b.finials()
    b.prow()
    b.supports()
    b.access_floors()
    b.shields()
    b.props()
    # statistics for the report / OBND
    xs, ys, zs = [], [], []
    for p in b.parts:
        for v in p['verts']:
            xs.append(v[0]); ys.append(v[1]); zs.append(v[2])
    stats = {'parts': len(b.parts), 'faces': sum(len(p['faces']) for p in b.parts), 'solids': len(b.collision),
             'decor': len(b.decor), 'min': [min(xs), min(ys), min(zs)], 'max': [max(xs), max(ys), max(zs)]}
    site = dict(b.site)
    site['v31'] = {'r_rim': R_RIM, 'prow_center': [0.0, b.y_g], 'rear_y': b.y_r}
    return site, b.parts, b.collision, b.decor, stats
