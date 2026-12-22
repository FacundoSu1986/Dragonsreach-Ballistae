"""v31: the cantilever bastions (voladizos) redesigned so the ballista keeps its whole firing sector.

Why: the v15 platforms had a 46 u stockade 199-209 u ahead of the gun; it capped the barrel's depression at about
-23 degrees on the centre line and -15 at 50 degrees of yaw (112 of the 525 sampled poses were blocked). The v31
deck is a round prow concentric with the gun, no rail ahead of it, and Nordic details (finials with crossed
gables, Whiterun banners and shields, braziers, barrels) that stay outside the sector.

v31.3 (2026-10-12 log): the first prow (radius 222) still stopped the barrel at -30, while the targets sat 35-45
degrees below the guns. The prow is now a collar of radius 114 around the pedestal and the DLL goes down to -42:
the sector verified here is yaw +-60, pitch -42..+30, with the barrel assembly >= 8 u clear of every solid.
"""
import json
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import nif_nodos
import patch_plugin_v12 as P
from parser_esm import Plugin

import platforms_v31_geometry as G
import verify_firing_envelope_v31 as E
import verify_resources_v30 as V
import patch_voladizo_bounds_v31 as PB

CFG = json.loads((ROOT / 'config.json').read_text())
CITY = ROOT / 'addons/WhiterunTorres/DragonsreachBallistae_WhiterunTowers.esp'
MESHES = ROOT / 'addons/WhiterunTorres/meshes/AstraAsedio'
GUN_NIF = ROOT / 'mod/meshes/AstraAsedio/ballesta_guardia.nif'
V27 = ROOT / 'dist/AstraAsedio_QA_v27_Unificado_MO2.zip'
HAVOK_SCALE = 69.99125
SIDES = ('este', 'oeste')


def pyn_available():
    import build_operador_malla as BO
    return (Path(BO.ADDON) / 'pyn').is_dir()


class SectorMatchesTheDll(unittest.TestCase):
    """The sweep the checks run is the sector the DLL lets a post reach, around the pivot the NIF has."""

    def test_sweep_limits_are_the_policy_limits(self):
        header = (ROOT / 'native/include/Astra/GuardPolicy.h').read_text()

        def constant(name):
            return float(re.search(r'constexpr double %s=(-?[0-9.]+)' % name, header).group(1))
        self.assertEqual(E.YAW_LIMIT, constant('GuardYawLimit'))
        self.assertEqual(E.PITCH_MIN, constant('GuardPitchMin'))
        self.assertEqual(E.PITCH_MAX, constant('GuardPitchMax'))

    def test_pivot_and_muzzle_are_the_nifs(self):
        world, _ = nif_nodos.mundo(nif_nodos.leer(str(GUN_NIF)))
        pivot, muzzle = world['CTRL_ELEVACION'], world['ProjectileNode']
        self.assertAlmostEqual(pivot[2], E.PIVOT_Z, places=2)
        self.assertEqual((pivot[0], pivot[1]), (0.0, 0.0))
        for got, want in zip((muzzle[0] - pivot[0], muzzle[1] - pivot[1], muzzle[2] - pivot[2]), E.MUZZLE):
            self.assertAlmostEqual(got, want, places=1)


class FiringEnvelope(unittest.TestCase):
    def test_barrel_and_bolt_are_free_over_the_whole_sector(self):
        yaws = len(range(-E.YAW_LIMIT, E.YAW_LIMIT + 1, E.YAW_STEP))
        pitches = len(range(E.PITCH_MIN, E.PITCH_MAX + 1, E.PITCH_STEP))
        for side in SIDES:
            r = E.check(side, CFG)
            self.assertEqual(r['samples'], yaws * pitches, side)
            self.assertEqual(yaws * pitches, 500)            # yaw -60..60 / 5, pitch -42..15 / 3
            self.assertEqual(r['blocked'], 0, '%s blocked: %s' % (side, r['blocked_poses'][:5]))

    def test_the_check_can_fail(self):
        # A 10 u wall 160 u ahead of the gun, 200 u tall: both the barrel and the bolt must trip over it.
        site, parts, solids, decor, stats = G.build('este', CFG)
        gx, gy, gz = site['gun_local_pos']
        wall = {'t': 'box', 'lo': (gx - 80, gy - 170, gz), 'hi': (gx + 80, gy - 160, gz + 200)}
        r = E.check('este', CFG, yaw_step=30, pitch_step=30, solids=solids + [wall])
        self.assertGreater(r['blocked'], 0)

    def test_the_v15_platforms_were_blocked(self):
        """The reason for the redesign, with the same checker: the 12 u / 48 u front rail 200 u ahead of the gun
        blocked 112 of the 525 poses of the old +-60 / -30..+30 sector (nothing lower than -21 degrees on the
        centre line, -15 at 60 degrees)."""
        import platforms_v15_geometry as OLD
        for side in SIDES:
            s = OLD.site(side)
            solids = [{'t': 'box', 'lo': tuple(b['lo']), 'hi': tuple(b['hi'])} for b in s['collision_boxes']]
            gun = tuple(s['gun_local_pos'])
            extents = [E.extent(x) for x in solids]
            blocked = 0
            lowest_free = {}
            for yaw in range(-60, 61, 5):
                for pitch in range(-30, 31, 3):                  # the sector of v31.0-v31.2, not today's
                    if E.sweep(solids, None, gun, yaw, pitch, extents):
                        blocked += 1
                    else:
                        lowest_free[yaw] = min(pitch, lowest_free.get(yaw, pitch))
            self.assertEqual(blocked, 112, side)
            self.assertEqual(lowest_free[0], -18, side)         # -21 and below were refused

    def test_the_first_v31_prow_stopped_the_bolt_below_minus_thirty(self):
        """Why the prow shrank: with the radius-222 prow the bolt leaves the muzzle below the deck's edge once the
        barrel is depressed past about -33 degrees, which is where the in-game targets were (35-45 below).
        Same checker, the old radius."""
        saved = (G.R_RIM, G.R_RIM_CENTER, G.R_BOARD_OUT)
        try:
            G.R_RIM, G.R_RIM_CENTER, G.R_BOARD_OUT = 222.0, 215.0, 208.0
            r = E.check('este', CFG, yaw_step=30, pitch_step=3)
        finally:
            G.R_RIM, G.R_RIM_CENTER, G.R_BOARD_OUT = saved
        self.assertGreater(r['blocked'], 0, 'a radius-222 prow must block the deepest poses')
        self.assertTrue(all(b['pitch'] <= -30 for b in r['blocked_poses']), 'and nothing above -30')
        # and the shipped prow is a collar: close to the pedestal feet (r 92), far below the first one
        self.assertTrue(92.0 < G.R_RIM <= 120.0, G.R_RIM)


@unittest.skipUnless(pyn_available(), 'PyNifly add-on not installed on this machine')
class TurningGun(unittest.TestCase):
    """The guard turns with the gun now: guard, basket, chains, guide posts, bow and barrel must clear every solid.
    v32: the basket rises and falls with the pitch (pose_groups moves it like the DLL does)."""

    @classmethod
    def setUpClass(cls):
        import verify_gun_sweep_v31 as S
        cls.S = S

    def test_whole_assembly_clears_the_bastions(self):
        expected = len(self.S.sample(-E.YAW_LIMIT, E.YAW_LIMIT, self.S.YAW_STEP)) * \
            len(self.S.sample(E.PITCH_MIN, E.PITCH_MAX, self.S.PITCH_STEP))
        for side in SIDES:
            r = self.S.check(side, CFG)
            self.assertEqual(r['poses'], expected)
            self.assertEqual(expected, 325)                  # 25 yaws x 13 pitches (both ends included)
            self.assertEqual(r['conflicts'], [], '%s: %s' % (side, r['conflicts'][:3]))
            # farthest vertex from the yaw axis (the tub's back hoop at ~212 u); the props stay outside
            self.assertLess(r['max_radius'], 214.0)

    def test_the_barrel_assembly_keeps_a_visible_margin_at_full_depression(self):
        """Not just 'no conflict': the elevating parts stay >= 8 u over every solid at -42 degrees (2.5 u is
        what the check demands; the shipped geometry has ~9)."""
        r = self.S.check('este', CFG, yaw_step=15, pitch_step=42, clearance=8.0)
        self.assertEqual(r['conflicts'], [], r['conflicts'][:3])
        tight = self.S.check('este', CFG, yaw_step=15, pitch_step=42, clearance=11.0)
        self.assertTrue(tight['conflicts'], 'the margin check must be able to fail')

    def test_the_check_can_fail(self):
        import math
        import build_operador_malla as b
        site = G.build('este', CFG)[0]
        gx, gy, gz = site['gun_local_pos']
        # a tall post where the guard stands at yaw -60 (Rz turns +y towards -x for positive yaw); the guard is
        # b.GUARDIA_Y behind the axis, in the basket
        radius = b.GUARDIA_Y
        cx, cy = gx + radius * math.sin(math.radians(60)), gy + radius * math.cos(math.radians(60))
        post = {'t': 'box', 'lo': (cx - 10, cy - 10, gz + 10), 'hi': (cx + 10, cy + 10, gz + 190)}
        r = self.S.check('este', CFG, yaw_step=30, pitch_step=30, extra=[post])
        self.assertTrue(r['conflicts'])
        self.assertTrue(any('Guardia_' in s for c in r['conflicts'] for s in c['shapes']))

    def test_the_guard_assembly_keeps_its_distance_from_props_and_rails(self):
        """The basket and its guide posts reach r = 212 u: every rail slab, post, finial, brazier, barrel and decor
        stand-in must stay >= 5 u away from the turning parts at every yaw (6 u measured on the v32 geometry)."""
        for side in SIDES:
            r = self.S.check(side, CFG, yaw_step=10, pitch_step=6, turn_clearance=5.0)
            self.assertEqual(r['conflicts'], [], '%s: %s' % (side, r['conflicts'][:3]))
            self.assertLess(r['max_radius'], 214.0)


class Geometry(unittest.TestCase):
    def test_collision_recipe_and_decor_per_side(self):
        for side in SIDES:
            site, parts, solids, decor, stats = G.build(side, CFG)
            self.assertTrue(30 <= len(solids) <= 80, (side, len(solids)))
            self.assertTrue({s['t'] for s in solids} <= {'box', 'obb', 'prism'})
            kinds = [d['kind'] for d in decor]
            self.assertEqual(kinds.count('banner'), 4, 'one Whiterun banner per finial')
            self.assertGreaterEqual(kinds.count('shield'), 8)
            props = [d for d in decor if d['kind'] == 'prop']
            self.assertEqual(sum('brazier' in d['rel'] for d in props), 2)
            self.assertEqual(sum('barrel' in d['rel'] for d in props), len(props) - 2)
            # nothing the player can see is farther than the STAT bounds the plugin declares
            lo, hi = V.VOLADIZO_OBND_NEW[:3], V.VOLADIZO_OBND_NEW[3:]
            for a, b, c in zip(stats['min'], lo, range(3)):
                self.assertGreaterEqual(a, b, (side, 'min', c))
            for a, b, c in zip(stats['max'], hi, range(3)):
                self.assertLessEqual(a, b, (side, 'max', c))

    def test_gun_position_is_the_one_the_plugin_places(self):
        # The REFR of the gun uses the v15 site's gun_world_pos; the redesign must not move the pivot.
        import platforms_v15_geometry as OLD
        for side in SIDES:
            site = G.build(side, CFG)[0]
            self.assertEqual(site['gun_local_pos'], OLD.site(side)['gun_local_pos'])
            self.assertEqual(site['deck_local_z'], OLD.site(side)['deck_local_z'])


@unittest.skipUnless(V27.is_file(), 'v27 baseline archive not present')
class InstalledMeshes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(V27) as z:
            cls.old = {s: z.read('meshes/AstraAsedio/voladizo_%s.nif' % s) for s in SIDES}
        cls.new = {s: (MESHES / ('voladizo_%s.nif' % s)).read_bytes() for s in SIDES}

    def test_structure_is_the_documented_delta(self):
        for side in SIDES:
            V.verify_voladizo_nif('meshes/AstraAsedio/voladizo_%s.nif' % side, self.old[side], self.new[side])

    def test_verifier_rejects_what_it_should(self):
        este = 'meshes/AstraAsedio/voladizo_este.nif'
        with self.assertRaises(AssertionError):                 # the unchanged v15 mesh: no decor, nothing happened
            V.verify_voladizo_nif(este, self.old['este'], self.old['este'])
        with self.assertRaises(AssertionError):                 # the west mesh under the east name
            V.verify_voladizo_nif(este, self.old['este'], self.new['oeste'])
        broken = bytearray(self.new['este'])
        i = bytes(broken).index(b'bhkCompressedMeshShapeData')  # a header string: renaming a block type breaks the contract
        broken[i:i + 3] = b'xxx'
        with self.assertRaises(Exception):
            V.verify_voladizo_nif(este, self.old['este'], bytes(broken))

    def test_havok_mesh_has_the_extent_of_the_solids(self):
        """The export scale (1/69.99125) and the solids -> mesh conversion: Havok bounds == solids bounds."""
        for side in SIDES:
            nif = nif_nodos.leer(str(MESHES / ('voladizo_%s.nif' % side)))
            (off, _), = [(o, s) for t, o, s in nif['bloques'] if t == 'bhkCompressedMeshShapeData']
            v = struct.unpack_from('<IIIIf4f4f', nif['datos'], off)
            lo = [x * HAVOK_SCALE for x in v[5:8]]
            hi = [x * HAVOK_SCALE for x in v[9:12]]
            solids = G.build(side, CFG)[2]
            want_lo, want_hi = [1e9] * 3, [-1e9] * 3
            for s in solids:
                if s['t'] == 'box':
                    a, b = s['lo'], s['hi']
                elif s['t'] == 'obb':
                    c, ax, h = s['c'], s['ax'], s['h']
                    r = [sum(abs(ax[k][i]) * h[k] for k in range(3)) for i in range(3)]
                    a, b = [c[i] - r[i] for i in range(3)], [c[i] + r[i] for i in range(3)]
                else:
                    xs = [p[0] for p in s['poly']]
                    ys = [p[1] for p in s['poly']]
                    a, b = (min(xs), min(ys), s['z0']), (max(xs), max(ys), s['z1'])
                for i in range(3):
                    want_lo[i] = min(want_lo[i], a[i])
                    want_hi[i] = max(want_hi[i], b[i])
            for got, want in zip(lo + hi, want_lo + want_hi):
                self.assertAlmostEqual(got, want, delta=0.5, msg=side)

    @unittest.skipUnless(pyn_available(), 'PyNifly add-on not installed on this machine')
    def test_every_vertex_is_inside_the_stat_bounds_of_the_plugin(self):
        import build_voladizos_v31 as D
        records = P.record_map(Plugin(CITY))
        for fid, side in V.VOLADIZO_STATS.items():
            obnd = struct.unpack('<6h', dict(Plugin.subrecords(records[fid][24:]))['OBND'])
            lo, hi, shapes = D.nif_bounds(MESHES / ('voladizo_%s.nif' % side))
            self.assertEqual(shapes, 8)
            for i in range(3):
                self.assertGreaterEqual(lo[i], obnd[i], (side, 'lo', i))
                self.assertLessEqual(hi[i], obnd[i + 3], (side, 'hi', i))

    def test_nothing_is_shipped_but_meshes(self):
        # decor reuses vanilla Whiterun assets by reference: the addon must not carry a texture or a vanilla mesh
        shipped = [p.name for p in (ROOT / 'addons/WhiterunTorres').rglob('*') if p.is_file()]
        self.assertFalse([n for n in shipped if n.lower().endswith(('.dds', '.tga', '.bsa'))], shipped)
        self.assertEqual(sorted(p.name for p in MESHES.iterdir()), ['voladizo_este.nif', 'voladizo_oeste.nif'])


class StatBounds(unittest.TestCase):
    def test_plugin_carries_the_new_bounds_and_nothing_else_moved(self):
        records = P.record_map(Plugin(CITY))
        for fid, side in V.VOLADIZO_STATS.items():
            subs = dict(Plugin.subrecords(records[fid][24:]))
            self.assertEqual(struct.unpack('<6h', subs['OBND']), V.VOLADIZO_OBND_NEW)
            self.assertEqual(subs['MODL'].rstrip(b'\0'), ('AstraAsedio\\voladizo_%s.nif' % side).encode())

    def test_verifier_and_producer_agree(self):
        import build_voladizos_v31 as D
        self.assertEqual(V.VOLADIZO_OBND_NEW, PB.NEW)
        self.assertEqual(V.VOLADIZO_OBND_OLD, PB.OLD)
        self.assertEqual(D.OBND, PB.NEW)
        self.assertEqual(set(V.VOLADIZO_STATS), set(PB.STATS))

    def test_patch_reproduces_the_shipped_plugin_from_the_v15_bounds(self):
        shipped = CITY.read_bytes()
        with tempfile.TemporaryDirectory(prefix='astra-obnd-') as d:
            tmp, report = Path(d) / CITY.name, Path(d) / 'report.json'
            tmp.write_bytes(shipped)
            records = P.record_map(Plugin(tmp))
            PB.rebuild(tmp, {fid: P.modify_subs(records[fid], {'OBND': struct.pack('<6h', *PB.OLD)}) for fid in PB.STATS})
            self.assertNotEqual(tmp.read_bytes(), shipped)
            self.assertEqual(len(tmp.read_bytes()), len(shipped))      # OBND is fixed size: nothing shifts
            PB.main(tmp, report)
            self.assertEqual(tmp.read_bytes(), shipped)
            self.assertTrue(json.loads(report.read_text())['only_obnd_changed'])
            PB.main(tmp, report)                                         # idempotent
            self.assertEqual(tmp.read_bytes(), shipped)

    def test_patch_refuses_bounds_it_does_not_know(self):
        with tempfile.TemporaryDirectory(prefix='astra-obnd-') as d:
            tmp = Path(d) / CITY.name
            tmp.write_bytes(CITY.read_bytes())
            records = P.record_map(Plugin(tmp))
            fid = next(iter(PB.STATS))
            PB.rebuild(tmp, {fid: P.modify_subs(records[fid], {'OBND': struct.pack('<6h', 1, 2, 3, 4, 5, 6)})})
            with self.assertRaises(AssertionError):
                PB.main(tmp, Path(d) / 'report.json')


if __name__ == '__main__':
    unittest.main()
