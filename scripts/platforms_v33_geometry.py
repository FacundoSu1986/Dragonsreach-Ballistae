"""v33 platforms of the extra posts: a free-standing lookout for the bandit camps and a cap on the Whiterun gate arch.

Same deck, rim, prow collar, finials and rails as the v31 bastions (platforms_v31_geometry.Builder) around a
gun at the local origin looking along -y, with its own supports instead of the wall braces of the towers:

  campo   deck 260 u over the ground on four splayed logs with cross braces and a ramp up to the rear gap
          (local z = 0 is the ground under the gun; the logs bury 240 u below it: the ground under a camp is only known to ±150 u)
  puerta  deck 20 u over the top of the gate arch (local z = 0 is the arch's top face, the wall occupies
          y 60..160 behind the front face), with two pairs of diagonal logs to the wall faces

Everything the gun and the guard sweep (verify_gun_sweep_v31 with the v31 tolerances) stays inside the same
envelope: prow collar R = 114 round the pedestal, rear deck 270 u deep, side rims at x = +-260.

Return of build(name, cfg): same tuple as platforms_v31_geometry.build.
"""
import math

import platforms_v31_geometry as G
from platforms_v31_geometry import Builder, _add, _mul, _sub, _unit

DECK_CAMP = 260.0
DECK_GATE = 20.0
REAR_Y = 270.0               # y of the rear rim (the guard sweep reaches 212 behind the gun axis)
WALL_FRONT_Y, WALL_BACK_Y = 60.0, 160.0      # the gate arch's thickness behind the gun (measured: 46..148, 100 u)
LEG_BURY = 240.0
SITES = ('campo', 'puerta')


class SiteBuilder(Builder):
    def __init__(self, name, cfg):
        mode = name
        Builder.__init__(self, 'este', cfg)         # parent init reads OLD.site(): replaced right below
        self.name = name
        self.mode = mode
        self.d = DECK_CAMP if mode == 'campo' else DECK_GATE
        self.y_g, self.y_r = 0.0, REAR_Y
        self.east = False                           # the rear gap is the centred one (-42..42): ladder / steps
        self.site = {'deck_local_z': self.d, 'floor_boxes': [{'hi': (0.0, REAR_Y, 0.0), 'lo': (0.0, 0.0, 0.0), 'name': 'rear', 'kind': 'floor'}],
                     'gun_local_pos': [0.0, 0.0, self.d], 'braces': []}

    # ---- supports -----------------------------------------------------------------------------------------
    def supports(self):
        if self.mode == 'campo':
            self._legs()
            self._ramp()
        else:
            self._corbels()

    def _log(self, name, a, b, r, solid_width=None):
        self.t.log(name, a, b, r, sides=8, bend=(0, 0), taper=(0.02, 0.03))
        self.obb(a, b, solid_width or 2 * r, solid_width or 2 * r)

    def _legs(self):
        d = self.d
        x = G.SIDE_X
        corners = [(-x, 0.0), (x, 0.0), (-x, REAR_Y), (x, REAR_Y)]
        for i, (cx, cy) in enumerate(corners):
            top = (cx, cy, d - 14.0)
            foot = (cx * 1.14, cy + (-34.0 if cy == 0.0 else 34.0), -LEG_BURY)     # splayed
            self._log('Leg%d' % i, top, foot, 12.0)
            self.iron_box('LegBand%d' % i, (cx, cy, d - 38.0), (1, 0, 0), (0, 0, 1), 26.0, 26.0, 5.0)
        # cross braces (an X on each side and across the rear), halfway up and at the knee height
        z0, z1 = d * 0.2, d * 0.78
        for s in (-1, 1):
            a0, b0 = (s * x * 1.07, 0.0 - 12.0, z0), (s * x * 1.07, REAR_Y + 12.0, z1)
            a1, b1 = (s * x * 1.07, 0.0 - 12.0, z1), (s * x * 1.07, REAR_Y + 12.0, z0)
            self._log('SideX%+d_a' % s, a0, b0, 5.5)
            self._log('SideX%+d_b' % s, a1, b1, 5.5)
        self._log('RearX_a', (-x * 1.07, REAR_Y + 12.0, z0), (x * 1.07, REAR_Y + 12.0, z1), 5.5)
        self._log('RearX_b', (-x * 1.07, REAR_Y + 12.0, z1), (x * 1.07, REAR_Y + 12.0, z0), 5.5)
        self._log('FrontBeam', (-x * 1.07, -12.0, z1), (x * 1.07, -12.0, z1), 6.0)
        # the prow collar hangs from the front beam
        for k, sx in enumerate((-90.0, 0.0, 90.0)):
            self._log('ProwStrut%d' % k, (sx, -12.0, z1), (sx * 0.6, -60.0, d - 30.0), 5.0)

    def _ramp(self):
        """A plank ramp from the ground behind the deck up to the rear gap (36 degrees), 84 u wide, with cleats."""
        d = self.d
        run = 360.0
        top = (0.0, REAR_Y, d - 2.0)
        bottom = (0.0, REAR_Y + run, 0.0)
        ax = _unit(_sub(top, bottom))
        nrm = (0.0, ax[2], -ax[1])                    # plane normal, +z side (ax[1] < 0: it runs towards -y going up)
        length = math.dist(top, bottom)
        n = 11
        for i in range(n):
            f = (i + 0.5) / n
            c = (0.0, bottom[1] + (top[1] - bottom[1]) * f, bottom[2] + (top[2] - bottom[2]) * f)
            self.t.plank('RampBoard%d' % i, (c[0], c[1], c[2]), (1, 0, 0), nrm,
                         84.0, length / n - 1.2, 7.0, fixed_width=True, kind='deck', twist=0.2)
        for s in (-1, 1):
            self._log('RampStringer%+d' % s, (s * 38.0, top[1] + 2.0, top[2] - 10.0), (s * 38.0, bottom[1], bottom[2] - 10.0), 6.0)
        # walkable solid: an oriented slab along the ramp
        up = nrm
        side = (1.0, 0.0, 0.0)
        mid = _mul(_add(top, bottom), 0.5)
        self.collision.append({'t': 'obb', 'c': (mid[0], mid[1], mid[2] - 4.0), 'ax': (ax, side, up), 'h': (length / 2.0, 42.0, 5.0)})

    def _corbels(self):
        d = self.d
        x = G.SIDE_X
        for k, sx in enumerate((-190.0, 0.0, 190.0)):
            a_front = (sx, WALL_FRONT_Y - 6.0, -150.0)
            b_front = (sx * 0.9, -60.0, d - 26.0)
            self._log('FrontCorbel%d' % k, a_front, b_front, 11.0)
            a_back = (sx, WALL_BACK_Y + 6.0, -150.0)
            b_back = (sx * 0.9, REAR_Y - 40.0, d - 26.0)
            self._log('RearCorbel%d' % k, a_back, b_back, 11.0)
        # straps that clamp the deck beams to the wall top
        for k, sx in enumerate((-190.0, 0.0, 190.0)):
            self.iron_box('WallStrap%d' % k, (sx, (WALL_FRONT_Y + WALL_BACK_Y) / 2.0, d - 14.0), (1, 0, 0), (0, 0, 1), 14.0, WALL_BACK_Y - WALL_FRONT_Y + 8.0, 4.0)

    def access_floors(self):
        pass                                          # no stair / bridge: the camp has a ramp, the gate is reached from the wall

    def shields(self):
        pass                                          # no decor pass for these posts (no vanilla shield / banner nifs)

    def props(self):
        pass


def build(name, cfg):
    if name not in SITES:
        raise ValueError(name)
    b = SiteBuilder(name, cfg)
    b.back_deck()
    b.rear_rim_and_rails()
    b.finials()
    b.prow()
    b.supports()
    xs, ys, zs = [], [], []
    for p in b.parts:
        for v in p['verts']:
            xs.append(v[0]); ys.append(v[1]); zs.append(v[2])
    stats = {'parts': len(b.parts), 'faces': sum(len(p['faces']) for p in b.parts), 'solids': len(b.collision),
             'decor': len(b.decor), 'min': [min(xs), min(ys), min(zs)], 'max': [max(xs), max(ys), max(zs)]}
    site = dict(b.site)
    site['v33'] = {'mode': name, 'deck': b.d, 'rear_y': REAR_Y}
    return site, b.parts, b.collision, b.decor, stats
